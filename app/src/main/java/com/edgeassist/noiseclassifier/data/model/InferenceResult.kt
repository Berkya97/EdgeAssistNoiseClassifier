package com.edgeassist.noiseclassifier.data.model

import com.edgeassist.noiseclassifier.config.CloudPath

data class InferenceResult(
    val label: String,
    val confidence: Float,
    val inferenceTimeMs: Long,
    val totalLatencyMs: Long,
    val bytesSent: Int = 0,
    val bytesReceived: Int = 0,
    val batteryDelta: Float = 0f,
    val modeUsed: ClassificationMode = ClassificationMode.EDGE,
    /** Mel spectrogram çıkarım süresi (ms). */
    val melExtractionMs: Long = 0,
    /** Cloud için toplam HTTP latency (ms); edge için 0. */
    val networkMs: Long = 0,
    /** Tüm sınıf olasılıkları (temporal smoothing / debug için) */
    val probabilities: FloatArray? = null,
    /** Son frame debug (panel için) */
    val debugFrame: DebugFrame? = null,
    /** Cloud çağrısı başarısız oldu ve çıkarım cihazda yapıldı. */
    val cloudFallback: Boolean = false,
    /** Uyarlanabilir modda bu pencere için verilen karar; diğer modlarda ve sessizlikte null. */
    val decision: AdaptiveDecision? = null,
    /** Sessizlik kapısı pencereyi eledi: bu pencere için çıkarım (edge ya da cloud) yapılmadı. */
    val inferenceSkipped: Boolean = false,
    /** Cloud çıkarımında kullanılan yol; cihazda yapılan çıkarımda null. */
    val cloudPath: CloudPath? = null,
    val serverTimings: ServerTimings? = null,
    /** Başarısız cloud isteğinde kaybedilen süre (ms); yalnızca [cloudFallback] ise dolu. */
    val cloudFailedMs: Long? = null,
    /** Pencerenin yakalanmasından işlenmeye başlamasına kadar geçen süre (ms); totalLatencyMs'e dahil değildir. */
    val queueMs: Float? = null,
    val windowIndex: Long? = null,
    val rms: Float? = null,
    /** Yalnızca CPU baskısını ölçmek için, sonuçtan sonra çıkarılan Mel'in süresi (ms); yapılmadıysa null. */
    val cpuProbeMs: Float? = null
) {
    // Not: cloudFallback ve sonrasındaki alanlar yalnızca loglama içindir ve bilerek
    // equals()/hashCode() dışında bırakılmıştır; böylece arayüzün StateFlow üzerinden
    // güncellenme sıklığı önceki sürümle aynı kalır.
    override fun equals(other: Any?): Boolean = other is InferenceResult &&
        label == other.label && confidence == other.confidence &&
        inferenceTimeMs == other.inferenceTimeMs && totalLatencyMs == other.totalLatencyMs &&
        bytesSent == other.bytesSent && bytesReceived == other.bytesReceived &&
        batteryDelta == other.batteryDelta && modeUsed == other.modeUsed &&
        melExtractionMs == other.melExtractionMs && networkMs == other.networkMs &&
        probabilities.contentEquals(other.probabilities) &&
        debugFrame == other.debugFrame

    override fun hashCode(): Int {
        var result = label.hashCode()
        result = 31 * result + confidence.hashCode()
        result = 31 * result + inferenceTimeMs.hashCode()
        result = 31 * result + totalLatencyMs.hashCode()
        result = 31 * result + bytesSent
        result = 31 * result + bytesReceived
        result = 31 * result + batteryDelta.hashCode()
        result = 31 * result + modeUsed.hashCode()
        result = 31 * result + melExtractionMs.hashCode()
        result = 31 * result + networkMs.hashCode()
        result = 31 * result + (probabilities?.contentHashCode() ?: 0)
        result = 31 * result + (debugFrame?.hashCode() ?: 0)
        return result
    }
}
