package com.edgeassist.noiseclassifier.metrics

import android.content.Context
import android.util.Log
import com.google.gson.GsonBuilder
import com.google.gson.JsonElement
import com.google.gson.JsonObject
import java.io.File

/**
 * Her kaydın koşulları: <externalFilesDir>/metrics/run_<oturum>.json (kural sırası ve eşikler, cloud
 * yolu, yapay yük, sunucu bilgisi, cihaz, model özeti...). Kayıt başlarken yazılır, sunucu bilgisi
 * gelince ve kayıt bitince güncellenir; uygulama kapanırsa baştaki hali kalır.
 */
object RunLogger {

    private const val TAG = "NoiseClassifier"
    private val gson = GsonBuilder().setPrettyPrinting().serializeNulls().disableHtmlEscaping().create()
    private val lock = Any()
    private var file: File? = null
    private var run: JsonObject? = null
    private var sessionId: Long = -1L

    fun start(context: Context, sessionId: Long, content: JsonObject) {
        synchronized(lock) {
            val dir = File(context.getExternalFilesDir(null) ?: context.filesDir, "metrics").apply { mkdirs() }
            this.sessionId = sessionId
            file = File(dir, "run_$sessionId.json")
            run = content
            writeLocked()
        }
    }

    /** Yalnızca hâlâ aynı oturum sürüyorsa ekler (gecikmiş bir sunucu yanıtı yeni kayda yazılmasın). */
    fun put(sessionId: Long, key: String, value: JsonElement) {
        synchronized(lock) {
            if (sessionId != this.sessionId) return
            run?.add(key, value) ?: return
            writeLocked()
        }
    }

    fun end(endTimestamp: Long, windows: Int) {
        synchronized(lock) {
            val r = run ?: return
            r.addProperty("end_timestamp", endTimestamp)
            r.addProperty("windows", windows)
            writeLocked()
            run = null
            file = null
            sessionId = -1L
        }
    }

    private fun writeLocked() {
        try {
            file?.writeText(gson.toJson(run) + "\n", Charsets.UTF_8)
        } catch (e: Exception) {
            Log.w(TAG, "RunLogger write failed: ${e.message}")
        }
    }
}
