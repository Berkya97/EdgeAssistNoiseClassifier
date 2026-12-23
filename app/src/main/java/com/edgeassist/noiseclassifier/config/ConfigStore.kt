package com.edgeassist.noiseclassifier.config

import android.content.Context
import java.io.File

/**
 * Ayar dosyası: <externalFilesDir>/config/experiment_config.json. Yoksa varsayılanlarla oluşturulur.
 * Kural sırası, eşikler ve sunucu adresi bu dosyadan, yeniden derlemeden değiştirilir.
 */
class ConfigStore(context: Context) {

    val file: File = File(
        File(context.getExternalFilesDir(null) ?: context.filesDir, "config"),
        "experiment_config.json"
    )

    /** @throws IllegalArgumentException dosya var ama geçersizse (dosyaya dokunulmaz) */
    fun load(): ExperimentConfig {
        if (!file.exists()) return ExperimentConfig().also { save(it) }
        return ExperimentConfig.parse(file.readText(Charsets.UTF_8))
    }

    fun save(config: ExperimentConfig) {
        file.parentFile?.mkdirs()
        file.writeText(config.toJsonString() + "\n", Charsets.UTF_8)
    }
}
