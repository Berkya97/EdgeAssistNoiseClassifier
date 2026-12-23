package com.edgeassist.noiseclassifier.metrics

import android.content.Context
import android.os.SystemClock
import android.util.Log
import java.io.BufferedWriter
import java.io.File
import java.io.FileWriter
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

/**
 * AKADEMİK ÖLÇÜM İÇİN KULLANIM KILAVUZU
 * =====================================
 * Güvenilir batarya delta ölçümü için:
 * 1. Telefonu şarjdan çıkar, en az 5 dk bekle (batarya stabilize olsun)
 * 2. Ekran parlaklığını sabit tut (örn %50)
 * 3. WiFi/Bluetooth/GPS durumunu her test için AYNI tut
 * 4. Uygulama dışındaki işlemleri kapat (Battery Saver KAPALI)
 * 5. Her modu EN AZ 5 DAKİKA çalıştır (Android batarya sayacı ~%1 çözünürlükte)
 *    - 5 dk edge: batarya ~%2-3 düşmeli
 *    - 5 dk cloud (WiFi): batarya ~%3-5 düşmeli
 * 6. Modlar arası soğuma süresi bırak (2-3 dk bekle)
 * 7. Her mod için 3 tekrar yap, ortalamasını al
 */

/**
 * Edge/Cloud/Adaptive modları arasında batarya etkisini karşılaştırmak için
 * oturum-seviyesi özet kaydedicisi.
 *
 * Singleton — her [startSession] yeni bir oturum başlatır, [endSession] biter.
 * CSV çıktısı TEK dosyada toplanır ve her oturum append edilir:
 *   <externalFilesDir>/metrics/session_summary_v2.csv
 * (v2: şarj sayacı sütunları eklendi; eski session_summary.csv dosyasına dokunulmaz.)
 *
 * Sonradan sona eklenen sütunlar: akım örneklerinden hesaplanan tüketim ([recordCurrentSample])
 * ve sessizlik hariç ortalamalar. Telefonda eski başlıklı bir session_summary_v2.csv varsa
 * silinmez; zaman damgalı bir adla kenara alınır ve yeni başlıkla yeni dosya açılır.
 */
object SessionLogger {

    private const val TAG = "NoiseClassifier"

    data class SessionSummary(
        val sessionId: Long,
        val mode: String,
        val startTimestamp: Long,
        val endTimestamp: Long,
        val durationMs: Long,
        val startBatteryPercent: Int,
        val endBatteryPercent: Int,
        val batteryDelta: Int,
        val inferenceCount: Int,
        val silenceCount: Int,
        val avgTotalLatencyMs: Double,
        val avgInferenceMs: Double,
        val avgNetworkMs: Double,
        val totalBytesSent: Long,
        val totalBytesReceived: Long,
        val batteryDropPerMinute: Double,
        /** Oturum başı ve sonundaki batarya şarj sayacı (µAh); cihaz desteklemiyorsa null. */
        val startChargeUah: Int? = null,
        val endChargeUah: Int? = null,
        // --- Aşağıdaki alanlar sonradan eklendi; CSV'de mevcut sütunların sonuna yazılır. ---
        /** Kullanılan akım örneği sayısı (oturum başında ve sonunda alınan örnekler dahil). */
        val currentSamples: Int = 0,
        /**
         * Akımın zamana göre toplamı (yamuk kuralı), ham ve işaretli: cihaz µA bildiriyorsa
         * birimi µAh'tir. İşaretin anlamı cihaza göre değişir (test telefonunda negatif =
         * tüketim); yorum analiz betiğine bırakılır. İkiden az örnek varsa null.
         */
        val currentIntegralUah: Double? = null,
        /** Zaman ağırlıklı ortalama akım, ham ve işaretli (cihazın bildirdiği birimde). */
        val currentMeanUa: Double? = null,
        /** Ardışık iki akım örneği arasındaki en uzun süre (ms); örnekleme kalitesi için. */
        val currentMaxGapMs: Long? = null,
        /** Sessiz olmayan pencere sayısı. */
        val nonSilentCount: Int = 0,
        /** Yalnızca sessiz olmayan pencereler üzerinden ortalamalar; böyle pencere yoksa null. */
        val avgTotalLatencyMsNonSilent: Double? = null,
        val avgInferenceMsNonSilent: Double? = null,
        val avgNetworkMsNonSilent: Double? = null
    ) {
        /** Oturumda tüketilen yük (µAh); pozitif = tüketim. */
        val chargeDeltaUah: Int?
            get() = if (startChargeUah != null && endChargeUah != null) startChargeUah - endChargeUah else null

        /** Oturum boyunca ortalama akım (mA). */
        val avgCurrentMa: Double?
            get() {
                val delta = chargeDeltaUah ?: return null
                if (durationMs <= 0L) return null
                return (delta / 1000.0) / (durationMs / 3_600_000.0)
            }

        val silenceRatio: Double
            get() = if (inferenceCount > 0) silenceCount.toDouble() / inferenceCount else 0.0

        val durationSec: Double
            get() = durationMs / 1000.0
    }

    private class ActiveSession(
        val sessionId: Long,
        val mode: String,
        val startTimestamp: Long,
        val startBatteryPercent: Int,
        val startChargeUah: Int?
    ) {
        var inferenceCount: Int = 0
        var silenceCount: Int = 0
        var sumTotalLatencyMs: Long = 0L
        var sumInferenceMs: Long = 0L
        var sumNetworkMs: Long = 0L
        var totalBytesSent: Long = 0L
        var totalBytesReceived: Long = 0L

        // Sessizlik hariç toplamlar
        var sumNonSilentTotalLatencyMs: Long = 0L
        var sumNonSilentInferenceMs: Long = 0L
        var sumNonSilentNetworkMs: Long = 0L

        // Akım entegrasyonu (zamanlar SystemClock.elapsedRealtime, ms)
        var currentSamples: Int = 0
        var firstCurrentAtMs: Long = 0L
        var lastCurrentAtMs: Long = 0L
        var lastCurrentUa: Int = 0
        /** Akım × süre toplamı (ham akım birimi × ms), işaretli. */
        var currentIntegralUaMs: Double = 0.0
        var maxCurrentGapMs: Long = 0L
    }

    private val lock = Any()
    private var active: ActiveSession? = null

    private val CSV_HEADER = listOf(
        "session_id",
        "mode",
        "start_timestamp",
        "end_timestamp",
        "duration_sec",
        "start_battery",
        "end_battery",
        "battery_delta",
        "inference_count",
        "silence_count",
        "silence_ratio",
        "avg_total_latency_ms",
        "avg_inference_ms",
        "avg_network_ms",
        "total_bytes_sent",
        "total_bytes_received",
        "battery_drop_per_minute",
        "start_charge_uah",
        "end_charge_uah",
        "charge_delta_uah",
        "avg_current_ma",
        "current_samples",
        "current_integral_uah",
        "current_mean_ua",
        "current_max_gap_ms",
        "nonsilent_count",
        "avg_total_latency_ms_nonsilent",
        "avg_inference_ms_nonsilent",
        "avg_network_ms_nonsilent"
    )

    private const val SUMMARY_FILE_NAME = "session_summary_v2.csv"

    /** Yeni oturum başlatır. Mevcut oturum varsa önce onu bitirir (özet yazılır). */
    fun startSession(context: Context, mode: String): Long {
        synchronized(lock) {
            if (active != null) {
                endSessionLocked(context)
            }
            val sessionId = System.currentTimeMillis()
            val battery = MetricsLogger.getCurrentBatteryPercent(context)
            val s = ActiveSession(
                sessionId = sessionId,
                mode = mode,
                startTimestamp = sessionId,
                startBatteryPercent = battery,
                startChargeUah = MetricsLogger.getChargeCounterUah(context)
            )
            // Entegrasyon oturumun başından başlasın diye ilk akım örneği burada alınır.
            MetricsLogger.getCurrentNowUa(context)?.let {
                addCurrentSampleLocked(s, SystemClock.elapsedRealtime(), it)
            }
            active = s
            Log.d(TAG, "SessionLogger.startSession: id=$sessionId mode=$mode battery=$battery%")
            return sessionId
        }
    }

    /**
     * Oturum sürerken alınan her akım örneği için çağrılır (ölçüm iş parçacığından).
     *
     * @param elapsedRealtimeMs örneğin alındığı an ([SystemClock.elapsedRealtime])
     * @param currentUa cihazın bildirdiği ham akım değeri (işaret ve birim değiştirilmez)
     */
    fun recordCurrentSample(elapsedRealtimeMs: Long, currentUa: Int) {
        synchronized(lock) {
            val s = active ?: return
            addCurrentSampleLocked(s, elapsedRealtimeMs, currentUa)
        }
    }

    /** Yamuk kuralıyla akım × süre toplamını günceller. [lock] tutulurken çağrılmalı. */
    private fun addCurrentSampleLocked(s: ActiveSession, atMs: Long, currentUa: Int) {
        if (s.currentSamples == 0) {
            s.firstCurrentAtMs = atMs
        } else {
            val dt = atMs - s.lastCurrentAtMs
            // Önceki oturumdan kalan, sırası bozulmuş bir örnek: yok say.
            if (dt < 0L) return
            s.currentIntegralUaMs += (s.lastCurrentUa.toDouble() + currentUa.toDouble()) / 2.0 * dt
            if (dt > s.maxCurrentGapMs) s.maxCurrentGapMs = dt
        }
        s.lastCurrentAtMs = atMs
        s.lastCurrentUa = currentUa
        s.currentSamples++
    }

    /** Oturumdaki her inference için çağrılır; toplamları biriktirir. */
    fun recordInference(
        totalMs: Long,
        inferenceMs: Long,
        networkMs: Long,
        bytesSent: Long,
        bytesReceived: Long,
        isSilence: Boolean
    ) {
        synchronized(lock) {
            val s = active ?: return
            s.inferenceCount++
            if (isSilence) {
                s.silenceCount++
            } else {
                s.sumNonSilentTotalLatencyMs += totalMs
                s.sumNonSilentInferenceMs += inferenceMs
                s.sumNonSilentNetworkMs += networkMs
            }
            s.sumTotalLatencyMs += totalMs
            s.sumInferenceMs += inferenceMs
            s.sumNetworkMs += networkMs
            s.totalBytesSent += bytesSent
            s.totalBytesReceived += bytesReceived
        }
    }

    /** Aktif oturumu bitirir, CSV'ye yazar ve özeti döndürür. */
    fun endSession(context: Context): SessionSummary? {
        synchronized(lock) {
            return endSessionLocked(context)
        }
    }

    private fun endSessionLocked(context: Context): SessionSummary? {
        val s = active ?: return null
        // Entegrasyon oturumun sonuna kadar sürsün diye son akım örneği burada alınır.
        MetricsLogger.getCurrentNowUa(context)?.let {
            addCurrentSampleLocked(s, SystemClock.elapsedRealtime(), it)
        }
        active = null

        val endTs = System.currentTimeMillis()
        val endBattery = MetricsLogger.getCurrentBatteryPercent(context)
        val durationMs = endTs - s.startTimestamp
        val delta = if (s.startBatteryPercent >= 0 && endBattery >= 0) {
            s.startBatteryPercent - endBattery
        } else 0

        val n = s.inferenceCount
        val avgTotal = if (n > 0) s.sumTotalLatencyMs.toDouble() / n else 0.0
        val avgInf = if (n > 0) s.sumInferenceMs.toDouble() / n else 0.0
        val avgNet = if (n > 0) s.sumNetworkMs.toDouble() / n else 0.0

        val dropPerMinute = if (durationMs > 0) {
            delta.toDouble() * 60_000.0 / durationMs.toDouble()
        } else 0.0

        val nonSilent = n - s.silenceCount
        val currentSpanMs = s.lastCurrentAtMs - s.firstCurrentAtMs
        val hasCurrent = s.currentSamples >= 2

        val summary = SessionSummary(
            sessionId = s.sessionId,
            mode = s.mode,
            startTimestamp = s.startTimestamp,
            endTimestamp = endTs,
            durationMs = durationMs,
            startBatteryPercent = s.startBatteryPercent,
            endBatteryPercent = endBattery,
            batteryDelta = delta,
            inferenceCount = n,
            silenceCount = s.silenceCount,
            avgTotalLatencyMs = avgTotal,
            avgInferenceMs = avgInf,
            avgNetworkMs = avgNet,
            totalBytesSent = s.totalBytesSent,
            totalBytesReceived = s.totalBytesReceived,
            batteryDropPerMinute = dropPerMinute,
            startChargeUah = s.startChargeUah,
            endChargeUah = MetricsLogger.getChargeCounterUah(context),
            currentSamples = s.currentSamples,
            currentIntegralUah = if (hasCurrent) s.currentIntegralUaMs / 3_600_000.0 else null,
            currentMeanUa = if (hasCurrent && currentSpanMs > 0L) {
                s.currentIntegralUaMs / currentSpanMs
            } else null,
            currentMaxGapMs = if (hasCurrent) s.maxCurrentGapMs else null,
            nonSilentCount = nonSilent,
            avgTotalLatencyMsNonSilent = if (nonSilent > 0) {
                s.sumNonSilentTotalLatencyMs.toDouble() / nonSilent
            } else null,
            avgInferenceMsNonSilent = if (nonSilent > 0) {
                s.sumNonSilentInferenceMs.toDouble() / nonSilent
            } else null,
            avgNetworkMsNonSilent = if (nonSilent > 0) {
                s.sumNonSilentNetworkMs.toDouble() / nonSilent
            } else null
        )

        appendToCsv(context, summary)
        Log.d(TAG, "SessionLogger.endSession: ${summary.mode} dur=${summary.durationSec}s " +
                "delta=${summary.batteryDelta}% n=${summary.inferenceCount}")
        return summary
    }

    /** Aktif oturumun canlı özeti (henüz bitmemiş — UI için). */
    fun getCurrentSummary(): SessionSummary? {
        synchronized(lock) {
            val s = active ?: return null
            val now = System.currentTimeMillis()
            val durationMs = now - s.startTimestamp
            val n = s.inferenceCount
            return SessionSummary(
                sessionId = s.sessionId,
                mode = s.mode,
                startTimestamp = s.startTimestamp,
                endTimestamp = now,
                durationMs = durationMs,
                startBatteryPercent = s.startBatteryPercent,
                endBatteryPercent = -1,
                batteryDelta = 0,
                inferenceCount = n,
                silenceCount = s.silenceCount,
                avgTotalLatencyMs = if (n > 0) s.sumTotalLatencyMs.toDouble() / n else 0.0,
                avgInferenceMs = if (n > 0) s.sumInferenceMs.toDouble() / n else 0.0,
                avgNetworkMs = if (n > 0) s.sumNetworkMs.toDouble() / n else 0.0,
                totalBytesSent = s.totalBytesSent,
                totalBytesReceived = s.totalBytesReceived,
                batteryDropPerMinute = 0.0,
                startChargeUah = s.startChargeUah
            )
        }
    }

    /**
     * Çok kaba tahmin: inference başına ortalama batarya düşüşü (%).
     * Yalnızca [inferenceCount] > 0 VE [batteryDelta] > 0 ise anlamlıdır.
     */
    fun estimateEnergyPerInference(summary: SessionSummary): Double {
        if (summary.inferenceCount <= 0 || summary.batteryDelta <= 0) return 0.0
        return summary.batteryDelta.toDouble() / summary.inferenceCount
    }

    private fun appendToCsv(context: Context, summary: SessionSummary) {
        try {
            val baseDir = context.getExternalFilesDir(null) ?: context.filesDir
            val metricsDir = File(baseDir, "metrics").apply { mkdirs() }
            val file = File(metricsDir, SUMMARY_FILE_NAME)
            val headerLine = CSV_HEADER.joinToString(",")
            setAsideIfHeaderDiffers(file, headerLine)
            val writeHeader = !file.exists() || file.length() == 0L
            BufferedWriter(FileWriter(file, true)).use { w ->
                if (writeHeader) {
                    w.write(headerLine)
                    w.newLine()
                }
                w.write(formatRow(summary))
                w.newLine()
            }
        } catch (e: Exception) {
            Log.w(TAG, "SessionLogger.appendToCsv failed: ${e.message}")
        }
    }

    /**
     * Dosya eski bir başlıkla (daha az sütunla) yazılmışsa silmeden kenara alır; böylece yeni
     * satırlar eski başlığın altına eklenmez. Yeniden adlandırma başarısız olursa dosya
     * yerinde kalır ve satırlar ona eklenir (yeni sütunlar sonda olduğu için veri kaybolmaz).
     */
    private fun setAsideIfHeaderDiffers(file: File, headerLine: String) {
        if (!file.exists() || file.length() == 0L) return
        val firstLine = file.bufferedReader().use { it.readLine() }?.trim()
        if (firstLine == headerLine) return
        val ts = SimpleDateFormat("yyyyMMdd_HHmmss", Locale.US).format(Date())
        val backup = File(file.parentFile, "session_summary_v2_${ts}_eski.csv")
        if (file.renameTo(backup)) {
            Log.d(TAG, "SessionLogger: eski başlıklı özet ${backup.name} olarak saklandı")
        } else {
            Log.w(TAG, "SessionLogger: eski başlıklı özet yeniden adlandırılamadı")
        }
    }

    fun getSummaryFile(context: Context): File {
        val baseDir = context.getExternalFilesDir(null) ?: context.filesDir
        return File(File(baseDir, "metrics"), SUMMARY_FILE_NAME)
    }

    private fun formatRow(s: SessionSummary): String {
        fun d(v: Double): String = String.format(Locale.US, "%.6f", v)
        return listOf(
            s.sessionId.toString(),
            s.mode,
            s.startTimestamp.toString(),
            s.endTimestamp.toString(),
            d(s.durationSec),
            s.startBatteryPercent.toString(),
            s.endBatteryPercent.toString(),
            s.batteryDelta.toString(),
            s.inferenceCount.toString(),
            s.silenceCount.toString(),
            d(s.silenceRatio),
            d(s.avgTotalLatencyMs),
            d(s.avgInferenceMs),
            d(s.avgNetworkMs),
            s.totalBytesSent.toString(),
            s.totalBytesReceived.toString(),
            d(s.batteryDropPerMinute),
            s.startChargeUah?.toString() ?: "",
            s.endChargeUah?.toString() ?: "",
            s.chargeDeltaUah?.toString() ?: "",
            s.avgCurrentMa?.let { d(it) } ?: "",
            s.currentSamples.toString(),
            s.currentIntegralUah?.let { d(it) } ?: "",
            s.currentMeanUa?.let { d(it) } ?: "",
            s.currentMaxGapMs?.toString() ?: "",
            s.nonSilentCount.toString(),
            s.avgTotalLatencyMsNonSilent?.let { d(it) } ?: "",
            s.avgInferenceMsNonSilent?.let { d(it) } ?: "",
            s.avgNetworkMsNonSilent?.let { d(it) } ?: ""
        ).joinToString(",")
    }
}
