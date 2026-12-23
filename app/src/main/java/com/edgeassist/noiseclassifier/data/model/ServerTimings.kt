package com.edgeassist.noiseclassifier.data.model

/** Sunucunun yanıtında bildirdiği süreler (ms) ve ses denetimi. Eski sunucu bildirmezse null. */
data class ServerTimings(
    /** Ön işleme: ham ses yolunda RMS eşitleme + STFT/log-Mel; Mel yolunda boyutlama + normalizasyon. */
    val preprocessMs: Float?,
    /** Yalnızca modelin süresi. */
    val modelMs: Float?,
    /** Sunucudaki çıkarım iş parçacığını bekleme. */
    val queueMs: Float?,
    /** İsteğin sunucuda geçirdiği toplam süre (yapay gecikme hariç). */
    val handlerMs: Float?,
    /** Sunucunun çözdüğü ses telefonun gönderdiği özetle aynı mı: ok ya da uyuşmayan alanlar (ham ses yolu). */
    val audioCheck: String?
)
