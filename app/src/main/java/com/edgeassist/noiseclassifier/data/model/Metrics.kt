package com.edgeassist.noiseclassifier.data.model

/**
 * Uyarlanabilir kararın dayandığı ölçümler.
 *
 * - [rttMs]: son RTT örneği; bilinmiyorsa, ölçüm başarısızsa ya da bayatsa Long.MAX_VALUE.
 * - [cpuLoad]: CPU baskısı (%). Bkz. CpuMonitor.pressurePercent().
 */
data class Metrics(
    val rttMs: Long = Long.MAX_VALUE,
    val batteryLevel: Int = 100,
    val cpuLoad: Float = 0f,
    /** Karar anında RTT örneğinin yaşı (ms); örnek yoksa -1. */
    val rttAgeMs: Long = -1L,
    /** Bu sürecin kullandığı CPU, cihazın toplam kapasitesinin yüzdesi; bilinmiyorsa -1. */
    val processCpuPercent: Float = -1f
)
