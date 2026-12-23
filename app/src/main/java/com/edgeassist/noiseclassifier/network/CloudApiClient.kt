package com.edgeassist.noiseclassifier.network

import android.util.Log
import com.edgeassist.noiseclassifier.audio.AudioRecorder
import com.edgeassist.noiseclassifier.config.CloudPath
import com.edgeassist.noiseclassifier.config.ExperimentConfig
import com.edgeassist.noiseclassifier.data.model.ClassificationMode
import com.edgeassist.noiseclassifier.data.model.InferenceResult
import com.edgeassist.noiseclassifier.data.model.ServerTimings
import com.google.gson.Gson
import com.google.gson.JsonObject
import com.google.gson.JsonParser
import com.google.gson.annotations.SerializedName
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import java.io.IOException
import java.nio.ByteBuffer
import java.nio.ByteOrder
import java.util.concurrent.TimeUnit
import java.util.zip.CRC32

class CloudApiClient {

    /** Kayıt başlarken ayar dosyasındaki adresle değiştirilir. */
    @Volatile var baseUrl: String = ExperimentConfig.DEFAULT_SERVER_URL

    companion object {
        private const val TAG = "NoiseClassifier"
        private const val CONNECT_TIMEOUT_SEC = 5L
        private const val READ_TIMEOUT_SEC = 5L
        /** RTT ölçümü için üst sınır. Bundan uzun süren bir ping "ölçülemedi" sayılır. */
        private const val PING_TIMEOUT_MS = 2000L
        private val JSON_MEDIA_TYPE = "application/json; charset=utf-8".toMediaType()
        private val PCM_MEDIA_TYPE = "application/octet-stream".toMediaType()

        /** 16 bit örnekleri sunucunun beklediği bayt sırasına (little-endian) çevirir. */
        fun toLittleEndianPcm(samples: ShortArray): ByteArray {
            val buffer = ByteBuffer.allocate(samples.size * 2).order(ByteOrder.LITTLE_ENDIAN)
            buffer.asShortBuffer().put(samples)
            return buffer.array()
        }
    }

    private val client = OkHttpClient.Builder()
        .connectTimeout(CONNECT_TIMEOUT_SEC, TimeUnit.SECONDS)
        .readTimeout(READ_TIMEOUT_SEC, TimeUnit.SECONDS)
        .build()

    /** Ping için aynı bağlantı havuzunu paylaşan, kısa zaman aşımlı istemci. */
    private val pingClient = client.newBuilder()
        .connectTimeout(PING_TIMEOUT_MS, TimeUnit.MILLISECONDS)
        .readTimeout(PING_TIMEOUT_MS, TimeUnit.MILLISECONDS)
        .callTimeout(PING_TIMEOUT_MS, TimeUnit.MILLISECONDS)
        .build()

    private val gson = Gson()

    /** Mel spectrogram features (64 x T), shape matches training. Server must accept this format. */
    data class PredictRequest(val mfcc: Array<FloatArray>)

    data class PredictResponse(
        val label: String,
        val confidence: Float,
        @SerializedName("inference_ms") val inferenceMs: Long,
        /** On sınıfın olasılıkları, labels.txt sırasıyla. Eski sunucu göndermezse null. */
        val probabilities: FloatArray?,
        @SerializedName("preprocess_ms") val preprocessMs: Float?,
        @SerializedName("model_ms") val modelMs: Float?,
        @SerializedName("queue_ms") val queueMs: Float?,
        @SerializedName("handler_ms") val handlerMs: Float?,
        @SerializedName("pcm_check") val pcmCheck: String?
    )

    /** Mel yolu: JSON gövde, telefondakiyle aynı model. */
    fun predict(mfccFeatures: Array<FloatArray>, sessionId: Long, windowIndex: Long): InferenceResult {
        val totalStart = System.nanoTime()
        val body = gson.toJson(PredictRequest(mfccFeatures)).toByteArray()
        val request = Request.Builder()
            .url("$baseUrl/predict")
            .header("X-Session", sessionId.toString())
            .header("X-Window-Id", windowIndex.toString())
            .post(body.toRequestBody(JSON_MEDIA_TYPE))
            .build()
        return execute(request, body.size, CloudPath.MEL, totalStart)
    }

    /**
     * Ham ses yolu: 16 kHz, tek kanal, little-endian PCM16 gövde. Başlıklardaki özetler (CRC32, en
     * küçük/büyük örnek, RMS, örnekleme hızı) sunucunun sesi doğru çözdüğünü denetlemesi içindir.
     */
    fun predictRaw(samples: ShortArray, rms: Float, sessionId: Long, windowIndex: Long): InferenceResult {
        val totalStart = System.nanoTime()
        val body = toLittleEndianPcm(samples)
        val crc = CRC32().apply { update(body) }.value
        val request = Request.Builder()
            .url("$baseUrl/predict_raw")
            .header("X-Session", sessionId.toString())
            .header("X-Window-Id", windowIndex.toString())
            .header("X-Sample-Rate", AudioRecorder.SAMPLE_RATE.toString())
            .header("X-PCM-CRC32", crc.toString())
            .header("X-PCM-Min", samples.minOrNull().toString())
            .header("X-PCM-Max", samples.maxOrNull().toString())
            .header("X-PCM-RMS", rms.toString())
            .post(body.toRequestBody(PCM_MEDIA_TYPE))
            .build()
        return execute(request, body.size, CloudPath.RAW, totalStart)
    }

    /** Sunucunun yüklü modelleri ve yapay gecikme ayarı (run.json için). Başarısızsa null. */
    fun info(): JsonObject? = try {
        pingClient.newCall(Request.Builder().url("$baseUrl/info").get().build()).execute().use { r ->
            if (r.isSuccessful) JsonParser.parseString(r.body?.string() ?: "").asJsonObject else null
        }
    } catch (e: Exception) {
        Log.w(TAG, "Server info failed: ${e.message}")
        null
    }

    private fun execute(request: Request, bytesSent: Int, cloudPath: CloudPath, totalStart: Long): InferenceResult {
        Log.d(TAG, "Cloud predict: sending $bytesSent bytes to ${request.url}")
        try {
            client.newCall(request).execute().use { response ->
                if (!response.isSuccessful) {
                    throw IOException("Server returned ${response.code}")
                }

                val body = response.body?.string()
                    ?: throw IOException("Empty response body")
                val bytesReceived = body.toByteArray().size

                val result = gson.fromJson(body, PredictResponse::class.java)
                val totalMs = (System.nanoTime() - totalStart) / 1_000_000

                Log.d(TAG, "Cloud predict: label=${result.label}, " +
                        "confidence=${result.confidence}, " +
                        "serverInference=${result.inferenceMs}ms, " +
                        "totalLatency=${totalMs}ms, bytesRx=$bytesReceived")

                return InferenceResult(
                    label = result.label,
                    confidence = result.confidence,
                    inferenceTimeMs = result.inferenceMs,
                    totalLatencyMs = totalMs,
                    bytesSent = bytesSent,
                    bytesReceived = bytesReceived,
                    networkMs = totalMs,
                    modeUsed = ClassificationMode.CLOUD,
                    probabilities = result.probabilities,
                    cloudPath = cloudPath,
                    serverTimings = ServerTimings(
                        preprocessMs = result.preprocessMs,
                        modelMs = result.modelMs,
                        queueMs = result.queueMs,
                        handlerMs = result.handlerMs,
                        audioCheck = result.pcmCheck
                    )
                )
            }
        } catch (e: Exception) {
            val totalMs = (System.nanoTime() - totalStart) / 1_000_000
            Log.e(TAG, "Cloud predict failed after ${totalMs}ms: ${e.message}")
            throw e
        }
    }

    /**
     * Measure round-trip time to the server via GET /ping.
     * Returns RTT in milliseconds, or Long.MAX_VALUE on failure.
     */
    fun ping(): Long {
        val start = System.nanoTime()
        return try {
            val request = Request.Builder()
                .url("$baseUrl/ping")
                .get()
                .build()

            pingClient.newCall(request).execute().use { response ->
                val rtt = (System.nanoTime() - start) / 1_000_000
                if (response.isSuccessful) {
                    Log.d(TAG, "Ping RTT: ${rtt}ms")
                    rtt
                } else {
                    Log.w(TAG, "Ping failed with status ${response.code}")
                    Long.MAX_VALUE
                }
            }
        } catch (e: Exception) {
            Log.w(TAG, "Ping failed: ${e.message}")
            Long.MAX_VALUE
        }
    }
}
