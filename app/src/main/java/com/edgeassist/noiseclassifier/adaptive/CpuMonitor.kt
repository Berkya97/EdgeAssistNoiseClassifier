package com.edgeassist.noiseclassifier.adaptive

import android.os.Debug
import android.os.Process
import android.os.SystemClock

/**
 * Android 8+ (API 26+) üzerinde çalışan CPU ölçümü.
 *
 * Android 8'den itibaren /proc/stat üçüncü taraf uygulamalara kapalıdır; sistem geneli CPU
 * kullanımı okunamaz (okuma denemesi "Permission denied" verir). Bunun yerine iki sinyal
 * üretilir:
 *
 * 1. [pressurePercent] — CPU baskısı. Boru hattı iş parçacığı CPU'ya bağlı bir iş
 *    (bir pencerenin Mel çıkarımı) yürütürken, duvar saati süresinin yüzde kaçında
 *    ÇALIŞAMADIĞINI gösterir: 100 × (1 − CPU süresi / duvar süresi). 0 = iş parçacığı kesintisiz
 *    çalıştı; 80 = iş, harcadığı CPU süresinin 5 katı kadar sürdü. Başka süreçlerin ya da aynı
 *    süreçteki başka iş parçacıklarının yarattığı CPU çekişmesini yakalar; frekans düşürmeyi
 *    (thermal throttling) yakalamaz.
 *
 *    Eşik her yolda aynı anlama gelsin diye örnekleme yoldan bağımsızdır: saniyede bir örnek
 *    ([SAMPLE_INTERVAL_MS]), son [WINDOW] örnek. Mel'in zaten çıkarıldığı pencerelerde (edge yolu,
 *    Mel gönderen cloud yolu) o ölçümlerden saniyede biri alınır; Mel'in çıkarılmadığı
 *    pencerelerde (ham ses yolu, sessizlik) örnek zamanı geldiyse pencerenin sonucu alındıktan
 *    sonra bir Mel çıkarılır (InferenceRepository).
 *
 * 2. [processCpuPercent] — bu sürecin son örnekten beri harcadığı CPU süresi, cihazın toplam
 *    kapasitesinin (tüm çekirdekler) yüzdesi olarak. Uygulamanın kendi yükünü gösterir.
 */
object CpuMonitor {

    /** Baskı hesabındaki örnek sayısı. */
    const val WINDOW = 4

    /** İki örnek arasındaki süre. */
    const val SAMPLE_INTERVAL_MS = 1000L

    /**
     * Pencereler 250 ms'de bir, ses okuma bloklarından (64 ms) ötürü küçük oynamalarla gelir. Bu pay
     * olmadan 999. ms'de gelen pencere atlanır ve örnek aralığı 1250 ms'ye çıkardı.
     */
    private const val DUE_TOLERANCE_MS = 100L

    private val lock = Any()
    private val cpuNs = LongArray(WINDOW)
    private val wallNs = LongArray(WINDOW)
    private var next = 0
    private var count = 0
    private var lastSampleAtMs = -1L

    @Volatile private var pressure = 0f
    @Volatile private var procPercent = -1f
    private var lastProcCpuMs = -1L
    private var lastProcWallMs = -1L

    /**
     * Çağıran iş parçacığının CPU saati (ns). Desteklenmiyorsa -1.
     * İşi yapan iş parçacığında, işten hemen önce ve hemen sonra çağrılmalıdır.
     */
    fun threadCpuNanos(): Long = try {
        Debug.threadCpuTimeNanos()
    } catch (t: Throwable) {
        -1L
    }

    /** Yeni bir baskı örneğinin zamanı geldi mi? */
    fun isSampleDue(nowMs: Long = SystemClock.elapsedRealtime()): Boolean = synchronized(lock) {
        lastSampleAtMs < 0L || nowMs - lastSampleAtMs >= SAMPLE_INTERVAL_MS - DUE_TOLERANCE_MS
    }

    /**
     * CPU'ya bağlı bir iş için ölçülen CPU ve duvar sürelerini, örnek zamanı geldiyse kaydeder.
     * @return örnek kullanıldıysa true
     */
    fun offerWork(cpuNanos: Long, wallNanos: Long, nowMs: Long = SystemClock.elapsedRealtime()): Boolean {
        if (cpuNanos < 0L || wallNanos <= 0L) return false
        synchronized(lock) {
            if (!isSampleDue(nowMs)) return false
            lastSampleAtMs = nowMs
            cpuNs[next] = cpuNanos
            wallNs[next] = wallNanos
            next = (next + 1) % WINDOW
            if (count < WINDOW) count++
            var cpuSum = 0L
            var wallSum = 0L
            for (i in 0 until count) {
                cpuSum += cpuNs[i]
                wallSum += wallNs[i]
            }
            pressure = if (wallSum > 0L) {
                ((1.0 - cpuSum.toDouble() / wallSum.toDouble()) * 100.0).coerceIn(0.0, 100.0).toFloat()
            } else {
                0f
            }
        }
        return true
    }

    /** Son [WINDOW] örnekteki CPU baskısı (%), 0–100. Hiç örnek yoksa 0. */
    fun pressurePercent(): Float = pressure

    /** Baskı hesabındaki örnek sayısı (kaydın ilk saniyelerinde [WINDOW]'dan az). */
    fun sampleCount(): Int = synchronized(lock) { count }

    /**
     * Sürecin CPU kullanımını örnekler ve son değeri döndürür (toplam kapasitenin yüzdesi).
     * İlk çağrıda fark alınamadığı için -1 döner. Arka plan iş parçacığından çağrılır.
     */
    fun sampleProcessCpuPercent(): Float {
        val cpuMs = Process.getElapsedCpuTime()
        val wallMs = SystemClock.elapsedRealtime()
        synchronized(lock) {
            val prevCpu = lastProcCpuMs
            val prevWall = lastProcWallMs
            lastProcCpuMs = cpuMs
            lastProcWallMs = wallMs
            if (prevCpu >= 0L && wallMs > prevWall) {
                val cores = Runtime.getRuntime().availableProcessors().coerceAtLeast(1)
                val used = (cpuMs - prevCpu).toDouble() / ((wallMs - prevWall).toDouble() * cores)
                procPercent = (used * 100.0).coerceIn(0.0, 100.0).toFloat()
            }
        }
        return procPercent
    }

    /** Son örneklenen süreç CPU kullanımı (%); henüz örnek yoksa -1. */
    fun processCpuPercent(): Float = procPercent

    /** Yeni bir ölçüm oturumu başlarken eski örnekleri temizler. */
    fun reset() {
        synchronized(lock) {
            next = 0
            count = 0
            lastSampleAtMs = -1L
            pressure = 0f
            procPercent = -1f
            lastProcCpuMs = -1L
            lastProcWallMs = -1L
        }
    }
}
