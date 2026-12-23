package com.edgeassist.noiseclassifier.data.model

/**
 * Arka planda toplanan son ölçümlerin anlık görüntüsü (log satırlarına yazılır).
 * Desteklenmeyen ya da henüz ölçülmemiş değerler null'dır.
 */
data class Telemetry(
    /** Son başarılı RTT örneği (ms). Ping kapalıysa ya da başarısızsa null. */
    val rttMs: Long?,
    /** Son RTT denemesinin yaşı (ms). Hiç deneme yoksa null. */
    val rttAgeMs: Long?,
    val batteryPercent: Int,
    /** CPU baskısı (%): boru hattı iş parçacığının CPU bekleyerek geçirdiği süre payı. */
    val cpuPressurePercent: Float,
    /** Bu sürecin CPU kullanımı, toplam cihaz kapasitesinin yüzdesi. Bilinmiyorsa null. */
    val processCpuPercent: Float?,
    /** Batarya şarj sayacı (µAh). Cihaz desteklemiyorsa null. */
    val chargeCounterUah: Int?,
    /** Anlık batarya akımı (µA; işaret ve birim cihaza göre değişebilir). */
    val currentNowUa: Int?,
    val batteryVoltageMv: Int?,
    val batteryTempC: Float?
)
