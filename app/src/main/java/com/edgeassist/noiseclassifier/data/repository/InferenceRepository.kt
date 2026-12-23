package com.edgeassist.noiseclassifier.data.repository

import android.util.Log
import com.edgeassist.noiseclassifier.adaptive.AdaptiveDecisionEngine
import com.edgeassist.noiseclassifier.adaptive.CpuMonitor
import com.edgeassist.noiseclassifier.audio.AudioWindow
import com.edgeassist.noiseclassifier.config.CloudPath
import com.edgeassist.noiseclassifier.data.model.AdaptiveDecision
import com.edgeassist.noiseclassifier.data.model.ClassificationMode
import com.edgeassist.noiseclassifier.data.model.DebugFrame
import com.edgeassist.noiseclassifier.data.model.InferenceResult
import com.edgeassist.noiseclassifier.ml.MelSpectrogramExtractor
import com.edgeassist.noiseclassifier.ml.PredictionSmoother
import com.edgeassist.noiseclassifier.ml.TemporalDecisionLayer
import com.edgeassist.noiseclassifier.ml.TFLiteClassifier
import com.edgeassist.noiseclassifier.network.CloudApiClient

class InferenceRepository(
    private val melExtractor: MelSpectrogramExtractor,
    private val tfliteClassifier: TFLiteClassifier,
    private val cloudApiClient: CloudApiClient,
    private val adaptiveEngine: AdaptiveDecisionEngine,
    private val temporalLayer: TemporalDecisionLayer
) {

    companion object {
        private const val TAG = "NoiseClassifier"

        /**
         * Sessizlik kapısı: tüm modlarda ve yollarda yalnızca RMS. (16 Aralık 2026'ya kadar ortalama Mel
         * < -65 dB de eleniyordu. Bu ölçüt pencerenin kendi en yüksek değerine göre olduğu için sessizliği
         * değil kısa ve yüksek sesleri eliyordu; ham ses yolunda da Mel yok. measure_silence_overlap.py)
         */
        const val SILENCE_RMS_THRESHOLD = 0.0003f

        /**
         * TemporalDecisionLayer kendi içinde ortalama Mel'i de sınar (eşik -65). O katmana dokunmadan
         * kararı yalnızca RMS'e bırakmak için, eşiği hiçbir zaman tutmayan bu değer verilir.
         */
        private const val NEUTRAL_MEL_DB = 0f

        /** Mel spectrogram (dB) ortalaması; sessizlik kapısı için. */
        private fun computeMeanMelEnergyDb(melFeatures: Array<FloatArray>): Float {
            var sum = 0.0
            var count = 0
            for (row in melFeatures) for (v in row) {
                sum += v
                count++
            }
            return if (count == 0) -80f else (sum / count).toFloat()
        }
    }

    /**
     * Pencerenin Mel'i, yalnızca gerektiğinde ve en çok bir kez çıkarılır. Çıkarım tek iş parçacığında,
     * CPU'ya bağlı bir iştir: CPU süresi ile duvar süresi arasındaki fark, bu iş parçacığının CPU
     * bekleyerek geçirdiği zamanı (CPU baskısı) verir.
     */
    private inner class WindowMel(private val samples: ShortArray) {
        var wallNs: Long = 0L
            private set
        private var features: Array<FloatArray>? = null

        val extracted: Boolean get() = features != null

        fun get(): Array<FloatArray> = features ?: run {
            val cpuStart = CpuMonitor.threadCpuNanos()
            val start = System.nanoTime()
            val mel = melExtractor.extract(samples)
            wallNs = System.nanoTime() - start
            val cpuEnd = CpuMonitor.threadCpuNanos()
            if (cpuStart >= 0L && cpuEnd >= cpuStart) CpuMonitor.offerWork(cpuEnd - cpuStart, wallNs)
            features = mel
            mel
        }

        fun meanDb(): Float = features?.let { computeMeanMelEnergyDb(it) } ?: Float.NaN

        /**
         * Bu pencerede Mel çıkarılmadıysa ve CPU baskısı örneğinin zamanı geldiyse yalnızca ölçüm için
         * çıkarır. Pencerenin sonucu alındıktan sonra çağrılır. Dönen: süre (ms) ya da null.
         */
        fun probeCpuIfDue(): Float? {
            if (extracted || !CpuMonitor.isSampleDue()) return null
            get()
            return wallNs / 1e6f
        }
    }

    fun classify(
        mode: ClassificationMode,
        window: AudioWindow,
        cloudPath: CloudPath,
        sessionId: Long
    ): InferenceResult {
        val totalStart = System.nanoTime()
        val queueMs = (totalStart - window.capturedAtNs) / 1e6f
        val audioSamples = window.samples

        val rms = PredictionSmoother.computeRms(audioSamples)
        val pcmMin = audioSamples.minOrNull()?.toInt() ?: 0
        val pcmMax = audioSamples.maxOrNull()?.toInt() ?: 0
        Log.d(TAG, "Raw PCM min=$pcmMin max=$pcmMax, RMS=%.6f, samples=${audioSamples.size}".format(rms))

        val mel = WindowMel(audioSamples)

        if (rms < SILENCE_RMS_THRESHOLD) {
            val totalMs = (System.nanoTime() - totalStart) / 1_000_000
            Log.d(TAG, "Silence gate: rms=%.5f, skipping inference".format(rms))
            val (silenceResult, debugFrame) = temporalLayer.process(null, rms, NEUTRAL_MEL_DB)
            return silenceResult.copy(
                totalLatencyMs = totalMs,
                debugFrame = debugFrame?.copy(meanMelEnergy = Float.NaN),
                inferenceSkipped = true,
                queueMs = queueMs,
                windowIndex = window.index,
                rms = rms,
                cpuProbeMs = mel.probeCpuIfDue()
            )
        }

        val resolvedMode: ClassificationMode
        val result: InferenceResult
        var decision: AdaptiveDecision? = null

        when (mode) {
            ClassificationMode.EDGE -> {
                resolvedMode = ClassificationMode.EDGE
                result = runEdgeInference(mel.get())
            }
            ClassificationMode.CLOUD -> {
                resolvedMode = ClassificationMode.CLOUD
                result = runCloudWithFallback(cloudPath, window, rms, mel, sessionId)
            }
            ClassificationMode.ADAPTIVE -> {
                val d = adaptiveEngine.decide()
                decision = d
                resolvedMode = d.mode

                result = if (d.mode == ClassificationMode.CLOUD) {
                    runCloudWithFallback(cloudPath, window, rms, mel, sessionId)
                } else {
                    runEdgeInference(mel.get())
                }
            }
        }

        val resultWithProbs = ensureProbabilities(result)
        val totalMs = (System.nanoTime() - totalStart) / 1_000_000
        val melTimeMs = mel.wallNs / 1_000_000          // ham ses yolunda 0: Mel çıkarılmadı
        val meanMelDb = mel.meanDb()

        if (resultWithProbs.probabilities == null || resultWithProbs.probabilities!!.isEmpty()) {
            val stack = Thread.currentThread().stackTrace
            val hint = stack.getOrNull(2)?.let { "${it.className}.${it.methodName}(${it.fileName}:${it.lineNumber})" } ?: "unknown"
            Log.e(TAG, "probabilities LOST before temporal: result.label=${resultWithProbs.label} probs=${resultWithProbs.probabilities?.size ?: "null"}, caller hint=$hint")
            Log.e(TAG, "  stack: ${stack.take(8).joinToString(" <- ") { "${it.methodName}:${it.lineNumber}" }}")
        }
        check(resultWithProbs.probabilities != null && resultWithProbs.probabilities!!.isNotEmpty()) {
            "probabilities must be non-null and non-empty before temporalLayer.process()"
        }

        val (finalFromTemporal, debugFrame) = temporalLayer.process(resultWithProbs, rms, NEUTRAL_MEL_DB)
        val finalResult = finalFromTemporal.copy(
            totalLatencyMs = totalMs,
            melExtractionMs = melTimeMs,
            inferenceTimeMs = resultWithProbs.inferenceTimeMs,
            networkMs = resultWithProbs.networkMs,
            bytesSent = resultWithProbs.bytesSent,
            bytesReceived = resultWithProbs.bytesReceived,
            modeUsed = resolvedMode,
            debugFrame = debugFrame?.copy(meanMelEnergy = meanMelDb),
            cloudFallback = resultWithProbs.cloudFallback,
            decision = decision,
            queueMs = queueMs,
            windowIndex = window.index,
            rms = rms,
            cpuProbeMs = mel.probeCpuIfDue()
        )

        Log.d(TAG, "Classification complete: label=${finalResult.label}, " +
                "confidence=%.3f, ".format(finalResult.confidence) +
                "totalMs=$totalMs, mode=$resolvedMode")

        return finalResult
    }

    private fun runEdgeInference(melFeatures: Array<FloatArray>): InferenceResult {
        return tfliteClassifier.classify(melFeatures)
    }

    /** Ensures result has non-null, non-empty probabilities (zorunlu: Temporal null görmez). */
    private fun ensureProbabilities(result: InferenceResult): InferenceResult {
        val labels = tfliteClassifier.getLabels()
        val n = labels.size.coerceAtLeast(10)
        val existing = result.probabilities
        if (existing != null && existing.isNotEmpty() && existing.size == n) return result
        val idx = if (labels.isNotEmpty()) labels.indexOf(result.label).coerceIn(0, labels.size - 1) else 0
        val conf = result.confidence
        val probs = FloatArray(n) { i -> if (i == idx) conf else (1f - conf) / (n - 1).coerceAtLeast(1) }
        Log.d(TAG, "ensureProbabilities: filled synthetic size=$n (labels.size=${labels.size}) label=${result.label}")
        return result.copy(probabilities = probs)
    }

    fun resetTemporalLayer() {
        temporalLayer.reset()
    }

    /** İstek başarısız olursa çıkarım cihazda yapılır; ham ses yolunda Mel ancak o anda çıkarılır. */
    private fun runCloudWithFallback(
        cloudPath: CloudPath,
        window: AudioWindow,
        rms: Float,
        mel: WindowMel,
        sessionId: Long
    ): InferenceResult {
        if (cloudPath == CloudPath.MEL) mel.get()       // Mel süresi, başarısız isteğin süresine karışmasın
        val requestStart = System.nanoTime()
        return try {
            when (cloudPath) {
                CloudPath.RAW -> cloudApiClient.predictRaw(window.samples, rms, sessionId, window.index)
                CloudPath.MEL -> cloudApiClient.predict(mel.get(), sessionId, window.index)
            }
        } catch (e: Exception) {
            val failedMs = (System.nanoTime() - requestStart) / 1_000_000
            Log.w(TAG, "Cloud inference failed after ${failedMs}ms, falling back to EDGE: ${e.message}")
            runEdgeInference(mel.get()).copy(
                modeUsed = ClassificationMode.EDGE,
                cloudFallback = true,
                cloudFailedMs = failedMs
            )
        }
    }
}
