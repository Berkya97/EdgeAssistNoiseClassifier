package com.edgeassist.noiseclassifier.config

import com.edgeassist.noiseclassifier.data.model.ClassificationMode
import com.google.gson.GsonBuilder
import com.google.gson.JsonArray
import com.google.gson.JsonElement
import com.google.gson.JsonObject
import com.google.gson.JsonParser
import java.security.MessageDigest

/** Cloud yolunda sunucuya ne gönderilir. [logPath], CSV'deki path sütununun değeridir. */
enum class CloudPath(val key: String, val logPath: String, val displayName: String) {
    /** 1 sn'lik ham ses (PCM16) → /predict_raw, CNN14. Telefonda Mel çıkarılmaz. */
    RAW("raw", "cloud_raw", "Ham ses (CNN14)"),
    /** Telefonda çıkarılan Mel (JSON) → /predict, telefondakiyle aynı model. */
    MEL("mel", "cloud", "Mel (aynı model)")
}

/** Karar kurallarının baktığı ölçümler. Karşılaştırmanın yönü ölçümle birlikte sabittir. */
enum class RuleSignal(val key: String, val whenKey: String) {
    RTT("rtt_ms", "above"),
    BATTERY("battery_percent", "below"),
    CPU("cpu_pressure_percent", "above")
}

data class Rule(val signal: RuleSignal, val threshold: Double, val route: ClassificationMode)

/**
 * Uyarlanabilir modun kuralları: sırayla bakılır, koşulu tutan ilk kuralın yolu seçilir; hiçbiri
 * tutmazsa [defaultRoute]. Sıra ve eşikler yalnızca burada tanımlıdır (varsayılan: [DEFAULT]).
 */
data class RuleSet(val rules: List<Rule>, val defaultRoute: ClassificationMode) {

    data class Outcome(val route: ClassificationMode, val reason: String)

    /** @param rttMs bilinmiyorsa Long.MAX_VALUE */
    fun evaluate(rttMs: Long, batteryPercent: Int, cpuPressurePercent: Float): Outcome {
        for (r in rules) {
            when (r.signal) {
                RuleSignal.RTT -> if (rttMs.toDouble() > r.threshold) {
                    val reason = if (rttMs == Long.MAX_VALUE) REASON_RTT_UNAVAILABLE else REASON_RTT_HIGH
                    return Outcome(r.route, reason)
                }
                RuleSignal.BATTERY -> if (batteryPercent.toDouble() < r.threshold) {
                    return Outcome(r.route, REASON_BATTERY_LOW)
                }
                RuleSignal.CPU -> if (cpuPressurePercent.toDouble() > r.threshold) {
                    return Outcome(r.route, REASON_CPU_HIGH)
                }
            }
        }
        return Outcome(defaultRoute, REASON_DEFAULT)
    }

    fun toJson(): JsonObject = JsonObject().apply {
        add("rules", JsonArray().apply {
            rules.forEach { r ->
                add(JsonObject().apply {
                    addProperty("signal", r.signal.key)
                    addProperty("when", r.signal.whenKey)
                    addProperty("threshold", r.threshold)
                    addProperty("route", r.route.name.lowercase())
                })
            }
        })
        addProperty("default_route", defaultRoute.name.lowercase())
    }

    /** Sıra, eşikler ve yolların özeti; her log satırına yazılır. Aynı kurallar her zaman aynı kimliği verir. */
    val id: String by lazy {
        MessageDigest.getInstance("SHA-256").digest(toJson().toString().toByteArray(Charsets.UTF_8))
            .take(4).joinToString("") { "%02x".format(it) }
    }

    companion object {
        const val REASON_RTT_HIGH = "rtt_high"
        const val REASON_RTT_UNAVAILABLE = "rtt_unavailable"
        const val REASON_BATTERY_LOW = "battery_low"
        const val REASON_CPU_HIGH = "cpu_high"
        const val REASON_DEFAULT = "default"

        /** Önceki sürümle aynı sıra, eşikler ve yollar. */
        val DEFAULT = RuleSet(
            rules = listOf(
                Rule(RuleSignal.RTT, 150.0, ClassificationMode.EDGE),
                Rule(RuleSignal.BATTERY, 25.0, ClassificationMode.EDGE),
                Rule(RuleSignal.CPU, 80.0, ClassificationMode.CLOUD)
            ),
            defaultRoute = ClassificationMode.CLOUD
        )
    }
}

/** Yük programının bir basamağı: [seconds] boyunca [threads] iş parçacığı, %[dutyPercent] doluluk. */
data class LoadStep(val threads: Int, val dutyPercent: Int, val seconds: Double)

/**
 * Bir kaydın ayarları. Telefonda tek bir JSON dosyasında durur ([ConfigStore]) ve her kaydın
 * başında yeniden okunur; kullanılan değerler run_<oturum>.json dosyasına yazılır.
 */
data class ExperimentConfig(
    val cloudPath: CloudPath = CloudPath.RAW,
    val serverUrl: String = DEFAULT_SERVER_URL,
    /** Yapay CPU yükü: meşgul iş parçacığı sayısı (0 = kapalı) ve her birinin doluluk oranı (%). */
    val loadThreads: Int = 0,
    val loadDutyPercent: Int = 100,
    val rules: RuleSet = RuleSet.DEFAULT,
    /**
     * Kayıt içinde değişen yük (isteğe bağlı): basamaklar kaydın başından itibaren sırayla uygulanır,
     * sonuncusu bitince yukarıdaki sabit düzeye dönülür. Boşsa yük kayıt boyunca sabittir.
     */
    val loadSchedule: List<LoadStep> = emptyList(),
    /**
     * RTT ölçümünün yeri (yalnızca uyarlanabilir mod). true (varsayılan; dosyada alan yoksa da böyle): arka plan
     * iş parçacığında, periyodik. false: eski davranış, karar anında çıkarım iş parçacığında. İki davranışı aynı
     * koşullarda karşılaştırmak içindir.
     */
    val asyncProbing: Boolean = true
) {
    fun toJson(): JsonObject = JsonObject().apply {
        addProperty("cloud_path", cloudPath.key)
        addProperty("server_url", serverUrl)
        add("load", JsonObject().apply {
            addProperty("threads", loadThreads)
            addProperty("duty_percent", loadDutyPercent)
            // Program yoksa alan yazılmaz: önceki sürümün dosyasıyla aynı kalır.
            if (loadSchedule.isNotEmpty()) add("schedule", JsonArray().apply {
                loadSchedule.forEach { s ->
                    add(JsonObject().apply {
                        addProperty("threads", s.threads)
                        addProperty("duty_percent", s.dutyPercent)
                        addProperty("seconds", s.seconds)
                    })
                }
            })
        })
        rules.toJson().entrySet().forEach { (k, v) -> add(k, v) }
        // Varsayılan değerde alan yazılmaz: önceki sürümün dosyasıyla aynı kalır.
        if (!asyncProbing) addProperty("async_probing", false)
    }

    fun toJsonString(): String = GsonBuilder().setPrettyPrinting().disableHtmlEscaping().create().toJson(toJson())

    companion object {
        const val DEFAULT_SERVER_URL = "http://192.168.1.107:8000"
        const val MAX_LOAD_THREADS = 64
        const val MAX_SCHEDULE_STEPS = 500
        const val MIN_STEP_SECONDS = 0.5
        const val MAX_STEP_SECONDS = 3600.0

        /**
         * Dosyayı okur. Yanlış yazılmış bir ayarın sessizce varsayılana dönmesi ölçümü bozacağı için
         * bilinmeyen alan, eksik alan ve sınır dışı değer hata sayılır.
         *
         * @throws IllegalArgumentException açıklamasıyla
         */
        fun parse(text: String): ExperimentConfig {
            val root = try {
                JsonParser.parseString(text).asJsonObject
            } catch (e: Exception) {
                throw IllegalArgumentException("JSON okunamadı: ${e.message}")
            }
            checkKeys(root, setOf("cloud_path", "server_url", "load", "rules", "default_route", "async_probing"), "dosya")
            val pathKey = string(root, "cloud_path")
            val cloudPath = CloudPath.values().firstOrNull { it.key == pathKey }
                ?: throw IllegalArgumentException("cloud_path: '$pathKey' (raw ya da mel olmalı)")
            val url = string(root, "server_url").trimEnd('/')
            require(url.startsWith("http://") || url.startsWith("https://")) { "server_url: '$url'" }

            val load = required(root, "load").let { if (it.isJsonObject) it.asJsonObject else throw IllegalArgumentException("load bir nesne olmalı") }
            checkKeys(load, setOf("threads", "duty_percent", "schedule"), "load")
            val threads = whole(load, "threads", 0, MAX_LOAD_THREADS)
            val duty = whole(load, "duty_percent", 1, 100)
            val schedule = if (!load.has("schedule")) emptyList() else {
                val el = load.get("schedule")
                require(el.isJsonArray) { "load.schedule bir dizi olmalı" }
                require(el.asJsonArray.size() <= MAX_SCHEDULE_STEPS) { "load.schedule: en çok $MAX_SCHEDULE_STEPS basamak" }
                el.asJsonArray.mapIndexed { i, st ->
                    require(st.isJsonObject) { "load.schedule[$i] bir nesne olmalı" }
                    val o = st.asJsonObject
                    checkKeys(o, setOf("threads", "duty_percent", "seconds"), "load.schedule[$i]")
                    val seconds = number(o, "seconds")
                    require(seconds >= MIN_STEP_SECONDS && seconds <= MAX_STEP_SECONDS) {
                        "load.schedule[$i].seconds: $seconds ($MIN_STEP_SECONDS–$MAX_STEP_SECONDS sn olmalı)"
                    }
                    LoadStep(whole(o, "threads", 0, MAX_LOAD_THREADS), whole(o, "duty_percent", 1, 100), seconds)
                }
            }

            val array = required(root, "rules").let { if (it.isJsonArray) it.asJsonArray else throw IllegalArgumentException("rules bir dizi olmalı") }
            val rules = array.mapIndexed { i, el ->
                require(el.isJsonObject) { "rules[$i] bir nesne olmalı" }
                val o = el.asJsonObject
                checkKeys(o, setOf("signal", "when", "threshold", "route"), "rules[$i]")
                val key = string(o, "signal")
                val signal = RuleSignal.values().firstOrNull { it.key == key }
                    ?: throw IllegalArgumentException("rules[$i].signal: '$key'")
                require(string(o, "when") == signal.whenKey) { "rules[$i].when: $key için '${signal.whenKey}' olmalı" }
                Rule(signal, number(o, "threshold"), route(o, "route"))
            }
            require(rules.map { it.signal }.toSet().size == rules.size) { "rules: aynı ölçüm birden fazla kez geçiyor" }
            val asyncProbing = if (!root.has("async_probing")) true else root.get("async_probing").let {
                require(it.isJsonPrimitive && it.asJsonPrimitive.isBoolean) { "'async_probing' true ya da false olmalı" }
                it.asBoolean
            }
            return ExperimentConfig(
                cloudPath, url, threads, duty, RuleSet(rules, route(root, "default_route")), schedule, asyncProbing
            )
        }

        private fun checkKeys(o: JsonObject, allowed: Set<String>, where: String) {
            val extra = o.keySet() - allowed
            require(extra.isEmpty()) { "$where: bilinmeyen alan $extra" }
        }

        private fun required(o: JsonObject, key: String): JsonElement =
            o.get(key)?.takeIf { !it.isJsonNull } ?: throw IllegalArgumentException("'$key' alanı eksik")

        private fun string(o: JsonObject, key: String): String = required(o, key).let {
            require(it.isJsonPrimitive && it.asJsonPrimitive.isString) { "'$key' metin olmalı" }
            it.asString
        }

        private fun number(o: JsonObject, key: String): Double = required(o, key).let {
            require(it.isJsonPrimitive && it.asJsonPrimitive.isNumber) { "'$key' sayı olmalı" }
            it.asDouble.also { v -> require(v.isFinite() && v >= 0.0) { "'$key': $v" } }
        }

        private fun whole(o: JsonObject, key: String, min: Int, max: Int): Int {
            val v = number(o, key)
            require(v == Math.floor(v) && v >= min && v <= max) { "'$key': $v ($min–$max arası tam sayı olmalı)" }
            return v.toInt()
        }

        private fun route(o: JsonObject, key: String): ClassificationMode = when (val v = string(o, key)) {
            "edge" -> ClassificationMode.EDGE
            "cloud" -> ClassificationMode.CLOUD
            else -> throw IllegalArgumentException("'$key': '$v' (edge ya da cloud olmalı)")
        }
    }
}
