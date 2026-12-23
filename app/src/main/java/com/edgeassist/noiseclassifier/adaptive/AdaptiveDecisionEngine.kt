package com.edgeassist.noiseclassifier.adaptive

import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.os.BatteryManager
import android.os.SystemClock
import android.util.Log
import com.edgeassist.noiseclassifier.config.RuleSet
import com.edgeassist.noiseclassifier.data.model.AdaptiveDecision
import com.edgeassist.noiseclassifier.data.model.Metrics
import com.edgeassist.noiseclassifier.data.model.Telemetry
import com.edgeassist.noiseclassifier.network.CloudApiClient
import java.util.concurrent.Executors
import java.util.concurrent.ScheduledExecutorService
import java.util.concurrent.TimeUnit

/**
 * Uyarlanabilir karar motoru.
 *
 * Kuralların sırası, eşikleri ve yolları [rules] ile verilir (ayar dosyasından; varsayılan önceki
 * sürümle aynı: RTT > 150 ms → EDGE, batarya < %25 → EDGE, CPU > %80 → CLOUD, aksi hâlde CLOUD).
 *
 * - Ölçümler çıkarım yolundan çıkarıldı. RTT (ping), batarya ve süreç CPU'su bir arka plan
 *   iş parçacığında periyodik olarak örneklenir; [decide] yalnızca son değerleri okur ve
 *   çıkarım iş parçacığını bloke etmez. [asyncProbing] = false verilirse eski davranış
 *   (RTT ölçümünün [decide] içinde, çıkarım iş parçacığında yapılması) korunur; iki davranışı
 *   aynı koşullarda karşılaştırmak için bırakılmıştır (ayar dosyasında async_probing).
 * - CPU sinyali artık /proc/stat'tan okunmuyor (Android 8+'da okunamıyor); [CpuMonitor]
 *   kullanılıyor.
 * - Her karar, kendisini tetikleyen kuralla ([AdaptiveDecision.reason]) birlikte döner.
 */
class AdaptiveDecisionEngine(
    private val context: Context,
    private val cloudApiClient: CloudApiClient,
    asyncProbing: Boolean = true
) {

    /**
     * RTT ölçümünün yeri. Kayıt başlarken ayar dosyasındaki değerle değiştirilir ([startMonitoring]'den önce);
     * kayıt sürerken sabittir.
     */
    @Volatile var asyncProbing: Boolean = asyncProbing

    companion object {
        private const val TAG = "NoiseClassifier"

        const val RTT_PROBE_INTERVAL_MS = 2000L
        private const val CPU_PROBE_INTERVAL_MS = 2000L
        const val BATTERY_PROBE_INTERVAL_MS = 5000L
        /** Batarya akımı diğer batarya ölçümlerinden ayrı ve daha sık örneklenir. */
        private const val CURRENT_PROBE_INTERVAL_MS = 1000L

        /** Arka plan ölçümünde bundan eski bir RTT örneği "yok" sayılır. */
        const val RTT_MAX_AGE_MS = 3 * RTT_PROBE_INTERVAL_MS
    }

    /** Kayıt başlarken ayar dosyasındaki kurallarla değiştirilir; kayıt sürerken sabittir. */
    @Volatile var rules: RuleSet = RuleSet.DEFAULT

    /** Son RTT ölçümü; başarısız ya da hiç ölçülmemişse Long.MAX_VALUE. */
    @Volatile private var lastRttMs: Long = Long.MAX_VALUE
    /** Son RTT denemesinin zamanı (elapsedRealtime, ms); hiç deneme yoksa 0. */
    @Volatile private var lastRttAt: Long = 0L

    @Volatile private var cachedBattery: Int = 100
    @Volatile private var chargeUah: Int = Int.MIN_VALUE
    @Volatile private var currentUa: Int = Int.MIN_VALUE
    @Volatile private var voltageMv: Int = -1
    @Volatile private var tempTenthsC: Int = Int.MIN_VALUE

    /**
     * Her geçerli akım örneğinde çağrılır: (örnek zamanı [SystemClock.elapsedRealtime] ms,
     * cihazın bildirdiği ham akım). Oturum tüketiminin akımdan hesaplanması için kullanılır;
     * ölçüm iş parçacığında çağrıldığından hızlı dönmelidir.
     */
    @Volatile var currentSampleListener: ((elapsedRealtimeMs: Long, currentUa: Int) -> Unit)? = null

    private val executorLock = Any()
    private var executor: ScheduledExecutorService? = null

    /**
     * Arka plan ölçümlerini başlatır. Kayıt başlarken çağrılır.
     *
     * @param pingEnabled true ise sunucuya periyodik ping atılır (uyarlanabilir mod).
     *        Yalnız-edge ve yalnız-cloud oturumlarında false verilir; böylece bu oturumlara
     *        ek ağ trafiği eklenmez, yalnızca batarya ve CPU örneklenir.
     */
    fun startMonitoring(pingEnabled: Boolean) {
        synchronized(executorLock) {
            stopLocked()
            lastRttMs = Long.MAX_VALUE
            lastRttAt = 0L
            CpuMonitor.reset()

            val ex = Executors.newScheduledThreadPool(2) { r ->
                Thread(r, "edgeassist-telemetry").apply { isDaemon = true }
            }
            ex.scheduleWithFixedDelay(
                { guarded("battery") { probeBattery() } },
                0L, BATTERY_PROBE_INTERVAL_MS, TimeUnit.MILLISECONDS
            )
            ex.scheduleWithFixedDelay(
                { guarded("current") { probeCurrent() } },
                0L, CURRENT_PROBE_INTERVAL_MS, TimeUnit.MILLISECONDS
            )
            ex.scheduleWithFixedDelay(
                { guarded("cpu") { CpuMonitor.sampleProcessCpuPercent() } },
                0L, CPU_PROBE_INTERVAL_MS, TimeUnit.MILLISECONDS
            )
            if (pingEnabled && asyncProbing) {
                ex.scheduleWithFixedDelay(
                    { guarded("rtt") { probeRtt() } },
                    0L, RTT_PROBE_INTERVAL_MS, TimeUnit.MILLISECONDS
                )
            }
            executor = ex
            Log.d(TAG, "Telemetry started (ping=$pingEnabled, asyncProbing=$asyncProbing)")
        }
    }

    /** Arka plan ölçümlerini durdurur. Kayıt biterken çağrılır. */
    fun stopMonitoring() {
        synchronized(executorLock) { stopLocked() }
    }

    private fun stopLocked() {
        executor?.shutdownNow()
        executor = null
    }

    /**
     * Bu pencere için yolu seçer. Arka plan ölçümünde bloke etmez; eski davranışta
     * ([asyncProbing] = false) RTT örneği bayatsa ölçümü çağıran iş parçacığında yapar.
     */
    fun decide(): AdaptiveDecision {
        val startNs = System.nanoTime()
        val asyncProbing = asyncProbing     // bu karar boyunca tek değer

        if (!asyncProbing) {
            val at = lastRttAt
            if (at == 0L || SystemClock.elapsedRealtime() - at >= RTT_PROBE_INTERVAL_MS) {
                probeRtt()
            }
        }

        val now = SystemClock.elapsedRealtime()
        val rttAt = lastRttAt
        val rttAge = if (rttAt == 0L) -1L else now - rttAt
        val rtt = when {
            rttAt == 0L -> Long.MAX_VALUE
            asyncProbing && rttAge > RTT_MAX_AGE_MS -> Long.MAX_VALUE
            else -> lastRttMs
        }
        val battery = cachedBattery
        val cpu = CpuMonitor.pressurePercent()

        val (mode, reason) = rules.evaluate(rtt, battery, cpu)

        val metrics = Metrics(
            rttMs = rtt,
            batteryLevel = battery,
            cpuLoad = cpu,
            rttAgeMs = rttAge,
            processCpuPercent = CpuMonitor.processCpuPercent()
        )
        val decisionMicros = (System.nanoTime() - startNs) / 1_000L
        Log.d(TAG, "Adaptive -> $mode ($reason) | metrics=$metrics | ${decisionMicros}us")
        return AdaptiveDecision(mode, reason, metrics, decisionMicros)
    }

    /** Son ölçümlerin anlık görüntüsü; her log satırına yazılır (tüm modlarda). */
    fun snapshot(): Telemetry {
        val now = SystemClock.elapsedRealtime()
        val rttAt = lastRttAt
        val rtt = lastRttMs
        val charge = chargeUah
        val current = currentUa
        val voltage = voltageMv
        val temp = tempTenthsC
        val procCpu = CpuMonitor.processCpuPercent()
        return Telemetry(
            rttMs = if (rttAt != 0L && rtt != Long.MAX_VALUE) rtt else null,
            rttAgeMs = if (rttAt != 0L) now - rttAt else null,
            batteryPercent = cachedBattery,
            cpuPressurePercent = CpuMonitor.pressurePercent(),
            processCpuPercent = if (procCpu >= 0f) procCpu else null,
            chargeCounterUah = if (charge != Int.MIN_VALUE && charge != 0) charge else null,
            currentNowUa = if (current != Int.MIN_VALUE) current else null,
            batteryVoltageMv = if (voltage > 0) voltage else null,
            batteryTempC = if (temp != Int.MIN_VALUE) temp / 10f else null
        )
    }

    private inline fun guarded(what: String, block: () -> Unit) {
        try {
            block()
        } catch (t: Throwable) {
            Log.w(TAG, "Telemetry probe '$what' failed: ${t.message}")
        }
    }

    private fun probeRtt() {
        val rtt = try {
            cloudApiClient.ping()
        } catch (e: Exception) {
            Log.w(TAG, "RTT measurement failed: ${e.message}")
            Long.MAX_VALUE
        }
        lastRttMs = rtt
        lastRttAt = SystemClock.elapsedRealtime()
    }

    private fun probeBattery() {
        val status = context.registerReceiver(null, IntentFilter(Intent.ACTION_BATTERY_CHANGED))
        if (status != null) {
            val level = status.getIntExtra(BatteryManager.EXTRA_LEVEL, -1)
            val scale = status.getIntExtra(BatteryManager.EXTRA_SCALE, -1)
            if (level >= 0 && scale > 0) {
                cachedBattery = (level * 100) / scale
            }
            voltageMv = status.getIntExtra(BatteryManager.EXTRA_VOLTAGE, -1)
            tempTenthsC = status.getIntExtra(BatteryManager.EXTRA_TEMPERATURE, Int.MIN_VALUE)
        }
        val bm = context.getSystemService(Context.BATTERY_SERVICE) as? BatteryManager
        if (bm != null) {
            chargeUah = bm.getIntProperty(BatteryManager.BATTERY_PROPERTY_CHARGE_COUNTER)
        }
    }

    /** Anlık akımı okur; ham değer olduğu gibi saklanır ve dinleyiciye iletilir. */
    private fun probeCurrent() {
        val bm = context.getSystemService(Context.BATTERY_SERVICE) as? BatteryManager ?: return
        val v = bm.getIntProperty(BatteryManager.BATTERY_PROPERTY_CURRENT_NOW)
        val at = SystemClock.elapsedRealtime()
        currentUa = v
        if (v != Int.MIN_VALUE) currentSampleListener?.invoke(at, v)
    }
}
