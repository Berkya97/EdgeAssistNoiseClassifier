package com.edgeassist.noiseclassifier

import android.app.Activity
import android.app.Instrumentation
import android.os.Bundle
import android.os.SystemClock
import com.edgeassist.noiseclassifier.adaptive.AdaptiveDecisionEngine
import com.edgeassist.noiseclassifier.adaptive.CpuLoadGenerator
import com.edgeassist.noiseclassifier.adaptive.CpuMonitor
import com.edgeassist.noiseclassifier.audio.AudioWindow
import com.edgeassist.noiseclassifier.config.CloudPath
import com.edgeassist.noiseclassifier.config.ExperimentConfig
import com.edgeassist.noiseclassifier.config.LoadStep
import com.edgeassist.noiseclassifier.config.Rule
import com.edgeassist.noiseclassifier.config.RuleSet
import com.edgeassist.noiseclassifier.config.RuleSignal
import com.edgeassist.noiseclassifier.data.model.ClassificationMode
import com.edgeassist.noiseclassifier.data.model.InferenceResult
import com.edgeassist.noiseclassifier.data.repository.InferenceRepository
import com.edgeassist.noiseclassifier.ml.MelSpectrogramExtractor
import com.edgeassist.noiseclassifier.ml.TFLiteClassifier
import com.edgeassist.noiseclassifier.ml.TemporalDecisionLayer
import com.edgeassist.noiseclassifier.network.CloudApiClient
import java.io.File
import java.nio.ByteBuffer
import java.nio.ByteOrder
import kotlin.math.abs

/**
 * Uygulamanın kendi koduyla, cihaz ya da emülatör üzerinde çalışan denetimler. Ek paket gerektirmez:
 *
 *   gradlew assembleDebug assembleDebugAndroidTest
 *   adb install -r app-debug.apk ; adb install -r app-debug-androidTest.apk
 *   adb push pencereler.pcm /data/local/tmp/      (1 sn'lik PCM16 pencereler art arda; isteğe bağlı)
 *   adb shell am instrument -w -e server http://10.0.2.2:8011 -e pcm /data/local/tmp/pencereler.pcm \
 *       com.edgeassist.noiseclassifier.test/com.edgeassist.noiseclassifier.AppChecks
 *
 * server verilmezse yalnızca sunucusuz denetimler yapılır. Ham ses yolunun olasılıkları
 * <externalFilesDir>/checks_raw_probs.csv dosyasına yazılır (bilgisayarda doğrudan çağrıyla karşılaştırmak için).
 */
class AppChecks : Instrumentation() {

    private lateinit var args: Bundle
    private val lines = mutableListOf<String>()
    private var failures = 0

    override fun onCreate(arguments: Bundle?) {
        super.onCreate(arguments)
        args = arguments ?: Bundle()
        start()
    }

    override fun onStart() {
        super.onStart()
        section("kurallar") { checkRules() }
        section("ayar dosyası") { checkConfig() }
        section("CPU baskısı örneklemesi") { checkCpuSampling() }
        section("bayt sırası") { checkPcmBytes() }
        section("boru hattı") { checkPipeline() }
        section("RTT ölçümünün yeri") { checkProbing() }
        section("yapay yük") { checkLoad() }
        val out = Bundle()
        out.putString("stream", "\n" + lines.joinToString("\n") + "\n\nHATA SAYISI: $failures\n")
        finish(if (failures == 0) Activity.RESULT_OK else Activity.RESULT_CANCELED, out)
    }

    private fun section(name: String, block: () -> Unit) {
        lines += "== $name"
        try {
            block()
        } catch (t: Throwable) {
            failures++
            lines += "  HATA $name: ${t.javaClass.simpleName}: ${t.message} @ ${t.stackTrace.firstOrNull { "edgeassist" in it.className }}"
        }
    }

    private fun check(name: String, ok: Boolean, detail: String = "") {
        if (!ok) failures++
        lines += "  ${if (ok) "ok  " else "HATA"} $name${if (detail.isNotEmpty()) " ($detail)" else ""}"
    }

    // ------------------------------------------------------------------
    private fun checkRules() {
        // Önceki sürümdeki koşulların birebir kopyası; varsayılan kurallar aynı sonucu vermeli.
        fun old(rtt: Long, battery: Int, cpu: Float): Pair<ClassificationMode, String> = when {
            rtt > 150L -> ClassificationMode.EDGE to (if (rtt == Long.MAX_VALUE) "rtt_unavailable" else "rtt_high")
            battery < 25 -> ClassificationMode.EDGE to "battery_low"
            cpu > 80f -> ClassificationMode.CLOUD to "cpu_high"
            else -> ClassificationMode.CLOUD to "default"
        }
        var n = 0
        var bad = 0
        for (rtt in listOf(0L, 1L, 149L, 150L, 151L, 2000L, Long.MAX_VALUE))
            for (bat in listOf(0, 24, 25, 26, 100))
                for (cpu in listOf(0f, 79.99f, 80f, 80.01f, 100f)) {
                    val o = RuleSet.DEFAULT.evaluate(rtt, bat, cpu)
                    n++
                    if (o.route to o.reason != old(rtt, bat, cpu)) bad++
                }
        check("varsayılan kurallar önceki sürümle aynı", bad == 0, "$n durum")

        val cpuFirst = RuleSet(
            listOf(
                Rule(RuleSignal.CPU, 50.0, ClassificationMode.CLOUD),
                Rule(RuleSignal.RTT, 100.0, ClassificationMode.EDGE)
            ), ClassificationMode.EDGE
        )
        val o = cpuFirst.evaluate(120L, 10, 60f)
        check("sıra ve eşik değişince karar değişiyor", o.route == ClassificationMode.CLOUD && o.reason == "cpu_high")
        check("listede olmayan kural uygulanmıyor", cpuFirst.evaluate(50L, 10, 10f).reason == "default")
        check("kimlik kurallara bağlı", cpuFirst.id != RuleSet.DEFAULT.id && RuleSet.DEFAULT.copy().id == RuleSet.DEFAULT.id, RuleSet.DEFAULT.id)
    }

    private fun checkConfig() {
        val c = ExperimentConfig()
        check("yaz-oku aynı", ExperimentConfig.parse(c.toJsonString()) == c)
        val text = c.toJsonString()
        val broken = mapOf(
            "bozuk JSON" to "{",
            "yanlış yazılmış alan" to text.replace("\"threshold\"", "\"treshold\""),
            "bilinmeyen yol" to text.replace("\"raw\"", "\"ham\""),
            "ters koşul" to text.replaceFirst("\"above\"", "\"below\""),
            "sınır dışı yük" to text.replace("\"threads\": 0", "\"threads\": 65"),
            "tam sayı olmayan yük" to text.replace("\"threads\": 0", "\"threads\": 1.5"),
            "yinelenen kural" to text.replace("battery_percent", "rtt_ms").replace("\"below\"", "\"above\""),
            "eksik varsayılan yol" to text.replace(Regex(",\\s*\"default_route\": \"cloud\""), "")
        )
        for ((name, t) in broken) {
            val rejected = t != text && try { ExperimentConfig.parse(t); false } catch (e: IllegalArgumentException) { true }
            check("geçersiz dosya reddediliyor: $name", rejected)
        }

        // Yük programı (isteğe bağlı alan)
        check("program yokken dosyada schedule alanı yok", "schedule" !in text)
        val scheduled = c.copy(loadSchedule = listOf(LoadStep(0, 100, 10.0), LoadStep(8, 75, 12.0), LoadStep(0, 100, 4.5)))
        val st = scheduled.toJsonString()
        check("yük programı yaz-oku aynı", ExperimentConfig.parse(st) == scheduled && ExperimentConfig.parse(st) != c)
        check("boş program programsızla aynı", ExperimentConfig.parse(text.replace("\"duty_percent\": 100", "\"duty_percent\": 100, \"schedule\": []")) == c)
        val brokenSchedule = mapOf(
            "programda yanlış yazılmış alan" to (st to st.replaceFirst("\"seconds\"", "\"second\"")),
            "programda fazladan alan" to (st to st.replace("\"seconds\": 4.5", "\"seconds\": 4.5, \"note\": 1")),
            "çok kısa basamak" to (st to st.replace("\"seconds\": 4.5", "\"seconds\": 0.1")),
            "sınır dışı basamak yükü" to (st to st.replace("\"threads\": 8", "\"threads\": 65")),
            "sınır dışı basamak doluluğu" to (st to st.replace("\"duty_percent\": 75", "\"duty_percent\": 0")),
            "dizi olmayan program" to (text to text.replace("\"duty_percent\": 100", "\"duty_percent\": 100, \"schedule\": 5")),
            "boş değerli program" to (text to text.replace("\"duty_percent\": 100", "\"duty_percent\": 100, \"schedule\": null"))
        )
        for ((name, pair) in brokenSchedule) {
            val (source, t) = pair
            val rejected = t != source && try { ExperimentConfig.parse(t); false } catch (e: IllegalArgumentException) { true }
            check("geçersiz dosya reddediliyor: $name", rejected)
        }

        // RTT ölçümünün yeri (isteğe bağlı alan)
        check("varsayılanda async_probing açık ve dosyada alan yok", c.asyncProbing && "async_probing" !in text)
        val sync = c.copy(asyncProbing = false)
        val syncText = sync.toJsonString()
        check("async_probing kapalı yaz-oku aynı", ExperimentConfig.parse(syncText) == sync && ExperimentConfig.parse(syncText) != c)
        check("async_probing true yazılırsa varsayılanla aynı",
            ExperimentConfig.parse(syncText.replace("\"async_probing\": false", "\"async_probing\": true")) == c)
        check("async_probing kural kimliğini değiştirmiyor", sync.rules.id == c.rules.id)
        check("arayüzden değişiklik async_probing'i koruyor", !sync.copy(cloudPath = CloudPath.MEL, loadThreads = 4).let {
            ExperimentConfig.parse(it.toJsonString()).asyncProbing
        })
        for ((name, bad) in mapOf("metin" to "\"false\"", "sayı" to "0", "boş" to "null")) {
            val t = syncText.replace("\"async_probing\": false", "\"async_probing\": $bad")
            val rejected = t != syncText && try { ExperimentConfig.parse(t); false } catch (e: IllegalArgumentException) { true }
            check("geçersiz dosya reddediliyor: async_probing $name", rejected)
        }
    }

    // ------------------------------------------------------------------
    /** async_probing: açıkken ping arka planda atılır, kapalıyken yalnızca karar anında (çıkarım iş parçacığında). */
    private fun checkProbing() {
        val cloud = CloudApiClient().also { it.baseUrl = "http://127.0.0.1:9" }     // bağlantı reddedilir: ping hemen başarısız
        val engine = AdaptiveDecisionEngine(targetContext, cloud)
        check("varsayılan: arka planda", engine.asyncProbing)

        engine.startMonitoring(pingEnabled = true)
        Thread.sleep(700)
        val background = engine.snapshot().rttAgeMs
        val d1 = engine.decide()
        engine.stopMonitoring()
        check("açık: ping arka planda atılıyor", background != null && d1.reason == RuleSet.REASON_RTT_UNAVAILABLE,
            "yaş=$background neden=${d1.reason}")

        engine.asyncProbing = false
        engine.startMonitoring(pingEnabled = true)
        Thread.sleep(700)
        val before = engine.snapshot().rttAgeMs
        val d2 = engine.decide()
        val after = engine.snapshot().rttAgeMs
        engine.stopMonitoring()
        check("kapalı: arka planda ping yok", before == null, "yaş=$before")
        check("kapalı: ping karar anında atılıyor", after != null && d2.metrics.rttAgeMs in 0L..1000L && d2.reason == RuleSet.REASON_RTT_UNAVAILABLE,
            "yaş=${d2.metrics.rttAgeMs} neden=${d2.reason}")

        engine.startMonitoring(pingEnabled = false)
        Thread.sleep(300)
        val noPing = engine.snapshot().rttAgeMs
        engine.stopMonitoring()
        check("ping kapalıyken (edge/cloud modu) hiç ping yok", noPing == null, "yaş=$noPing")
    }

    private fun checkCpuSampling() {
        // 250 ms'de bir, ±64 ms oynayan pencereler: saniyede bir örnek
        CpuMonitor.reset()
        val rnd = java.util.Random(1)
        var accepted = 0
        for (i in 0 until 240) {
            val t = 10_000L + i * 250L + rnd.nextInt(65)
            if (CpuMonitor.offerWork(5_000_000L, 10_000_000L, t)) accepted++
        }
        check("60 sn'de yaklaşık 60 örnek", accepted in 58..62, "$accepted")
        check("baskı = 1 - CPU/duvar", abs(CpuMonitor.pressurePercent() - 50f) < 0.01f)
        check("son ${CpuMonitor.WINDOW} örnek", CpuMonitor.sampleCount() == 4)
        for (i in 0 until 4) CpuMonitor.offerWork(1_000_000L, 10_000_000L, 100_000L + i * 1000L)
        check("eski örnekler 4 örnekte siliniyor", abs(CpuMonitor.pressurePercent() - 90f) < 0.01f)
        CpuMonitor.reset()
        check("sıfırlama", CpuMonitor.sampleCount() == 0 && CpuMonitor.isSampleDue())
    }

    private fun checkPcmBytes() {
        val b = CloudApiClient.toLittleEndianPcm(shortArrayOf(1, -2, 0x1234, Short.MIN_VALUE, Short.MAX_VALUE))
        val expected = intArrayOf(0x01, 0x00, 0xFE, 0xFF, 0x34, 0x12, 0x00, 0x80, 0xFF, 0x7F).map { it.toByte() }.toByteArray()
        check("little-endian PCM16", b.contentEquals(expected))
    }

    // ------------------------------------------------------------------
    private fun checkPipeline() {
        val classifier = TFLiteClassifier(targetContext, enableDebugLogs = false).also { it.initialize() }
        val labels = classifier.getLabels()
        val cloud = CloudApiClient()
        val engine = AdaptiveDecisionEngine(targetContext, cloud)
        fun repository() = InferenceRepository(
            MelSpectrogramExtractor(enableDebugLogs = false), classifier, cloud, engine,
            TemporalDecisionLayer(labels, historySize = 1, silenceThresholdRms = 0.0003f, silenceThresholdMel = -65f)
        )
        fun window(samples: ShortArray, i: Long) = AudioWindow(samples, i, System.nanoTime())
        val repo = repository()

        // Sessizlik kapısı: yalnızca RMS, üç modda aynı
        val quiet = ShortArray(16000) { if (it % 2 == 0) 9 else -9 }              // RMS 0,000275
        val click = ShortArray(16000).also { for (k in 0 until 8) it[8000 + k] = if (k % 2 == 0) 20000 else -20000 }
        cloud.baseUrl = "http://127.0.0.1:9"                                          // bağlantı reddedilir
        for (m in ClassificationMode.values()) {
            val q = repo.classify(m, window(quiet, 0), CloudPath.RAW, 1L)
            val c = repo.classify(m, window(click, 1), CloudPath.RAW, 1L)
            check("kapı $m: RMS 0,000275 eleniyor, kısa darbe geçiyor", q.inferenceSkipped && q.label == "Silence" && !c.inferenceSkipped, "darbe RMS=${c.rms}")
        }
        // Cloud'a ulaşılamıyor: cihazda çıkarım
        val edge = repo.classify(ClassificationMode.EDGE, window(click, 2), CloudPath.RAW, 1L)
        for (p in CloudPath.values()) {
            val r = repo.classify(ClassificationMode.CLOUD, window(click, 3), p, 1L)
            check("düşüş ($p): cihazda çıkarım, edge ile aynı olasılıklar",
                // modeUsed seçilen yolu gösterir (önceki sürümdeki gibi CLOUD); gerçek yeri cloudFallback ayırır
                r.cloudFallback && r.cloudPath == null && r.cloudFailedMs != null && r.melExtractionMs >= 0L &&
                    r.probabilities.contentEquals(edge.probabilities), "kayıp ${r.cloudFailedMs} ms")
        }
        // Yolun CPU örneklemesi: edge yolunda fazladan Mel yok; ham ses yolunda yalnızca zamanı gelince
        CpuMonitor.reset()
        val e = List(3) { repo.classify(ClassificationMode.EDGE, window(click, 4L + it), CloudPath.RAW, 1L) }
        check("edge yolunda fazladan Mel yok", e.all { it.cpuProbeMs == null } && CpuMonitor.sampleCount() == 1)

        val url = args.getString("server")
        val pcmPath = args.getString("pcm")
        if (url == null || pcmPath == null) {
            lines += "  (server/pcm verilmedi: sunucu denetimleri atlandı)"
            classifier.close()
            return
        }
        cloud.baseUrl = url
        check("/info", cloud.info()?.get("raw_model")?.isJsonObject == true)
        check("/ping", cloud.ping() != Long.MAX_VALUE)
        val bytes = File(pcmPath).readBytes()
        val windows = List(bytes.size / 32000) { i ->
            ShortArray(16000).also { ByteBuffer.wrap(bytes, i * 32000, 32000).order(ByteOrder.LITTLE_ENDIAN).asShortBuffer().get(it) }
        }
        CpuMonitor.reset()
        val raw = mutableListOf<InferenceResult>()
        val t0 = SystemClock.elapsedRealtime()
        windows.forEachIndexed { i, w ->
            raw += repo.classify(ClassificationMode.CLOUD, window(w, i.toLong()), CloudPath.RAW, 2L)
            SystemClock.sleep(maxOf(0L, t0 + (i + 1) * 250L - SystemClock.elapsedRealtime()))      // uygulamanın hızı
        }
        val heard = raw.filter { !it.inferenceSkipped }
        check("ham ses: hepsi sunucuda", heard.all { it.cloudPath == CloudPath.RAW && !it.cloudFallback }, "${heard.size}/${raw.size} pencere")
        check("ham ses: 32 000 bayt gövde", heard.all { it.bytesSent == 32000 })
        check("ham ses: sunucunun ses denetimi ok", heard.all { it.serverTimings?.audioCheck == "ok" })
        check("ham ses: Mel çıkarılmadı", heard.all { it.melExtractionMs == 0L })
        check("ham ses: on gerçek olasılık", heard.all { r -> r.probabilities!!.size == 10 && abs(r.probabilities!!.sum() - 1f) < 1e-4f })
        val probes = raw.count { it.cpuProbeMs != null }
        val seconds = windows.size * 0.25
        check("ham ses: CPU örneği saniyede bir", abs(probes - seconds) <= 2.0, "$probes örnek / $seconds sn")
        File(targetContext.getExternalFilesDir(null), "checks_raw_probs.csv").writeText(
            raw.joinToString("\n") { r -> if (r.inferenceSkipped) "skip" else r.probabilities!!.joinToString(",") } + "\n")

        var same = 0
        var maxDiff = 0f
        windows.forEachIndexed { i, w ->
            val a = repo.classify(ClassificationMode.CLOUD, window(w, i.toLong()), CloudPath.MEL, 3L)
            val b = repo.classify(ClassificationMode.EDGE, window(w, i.toLong()), CloudPath.MEL, 3L)
            if (a.inferenceSkipped || (a.cloudPath == CloudPath.MEL && a.probabilities!!.indices.maxByOrNull { a.probabilities!![it] } ==
                    b.probabilities!!.indices.maxByOrNull { b.probabilities!![it] })) same++
            if (!a.inferenceSkipped) for (k in 0 until 10) maxDiff = maxOf(maxDiff, abs(a.probabilities!![k] - b.probabilities!![k]))
        }
        check("Mel yolu: cihazla aynı model, aynı karar", same == windows.size, "$same/${windows.size}, en büyük fark $maxDiff")
        classifier.close()
    }

    private fun checkLoad() {
        val cores = Runtime.getRuntime().availableProcessors()
        val load = CpuLoadGenerator()
        fun procPercent(): Float {
            CpuMonitor.reset()
            CpuMonitor.sampleProcessCpuPercent()
            SystemClock.sleep(2000)
            return CpuMonitor.sampleProcessCpuPercent()
        }
        val idle = procPercent()
        load.start(2, 50)
        val half = procPercent()
        load.start(2, 100)
        val full = procPercent()
        load.stop()
        SystemClock.sleep(300)
        val after = procPercent()
        val unit = 100f / cores
        check("yük düzeyi süreç CPU'suna yansıyor", full > half && half > idle && abs(full - idle - 2 * unit) < unit && after < half,
            "boşta %.1f, 2×%%50 %.1f, 2×%%100 %.1f, durunca %.1f; çekirdek başına %.1f".format(idle, half, full, after, unit))
        check("sabit yükte düzey bildiriliyor", run { load.start(3, 40); val l = load.level; load.stop(); l } == CpuLoadGenerator.Level(3, 40))

        // Yük programı: basamaklar sırayla ve zamanında, sonunda sabit düzeye dönüş
        val events = java.util.Collections.synchronizedList(mutableListOf<CpuLoadGenerator.Transition>())
        load.start(1, 50, listOf(LoadStep(2, 100, 1.0), LoadStep(0, 100, 0.5), LoadStep(3, 25, 1.0))) { events += it }
        SystemClock.sleep(500)
        val l1 = load.level                 // 0,50 sn
        SystemClock.sleep(750)
        val l2 = load.level                 // 1,25 sn
        SystemClock.sleep(750)
        val l3 = load.level                 // 2,00 sn
        SystemClock.sleep(1000)
        val l4 = load.level                 // 3,00 sn: program bitti
        load.stop()
        val ev = events.toList()
        val expected = listOf(CpuLoadGenerator.Level(2, 100), CpuLoadGenerator.Level(0, 100), CpuLoadGenerator.Level(3, 25), CpuLoadGenerator.Level(1, 50))
        check("yük programı basamakları sırayla uygulanıyor", listOf(l1, l2, l3, l4) == expected, "$l1 $l2 $l3 $l4")
        check("geçişler bildiriliyor", ev.map { it.index } == listOf(0, 1, 2, 3) && ev.map { it.level } == expected &&
            ev.map { it.plannedOffsetMs } == listOf(0L, 1000L, 1500L, 2500L))
        val late = ev.map { it.actualOffsetMs - it.plannedOffsetMs }
        check("geçişler zamanında", late.isNotEmpty() && late.all { it in 0L..100L }, "gecikmeler $late ms")
        check("geçiş saatleri telefonun saatiyle tutarlı", ev.size == 4 &&
            abs((ev[3].wallMs - ev[0].wallMs) - (ev[3].actualOffsetMs - ev[0].actualOffsetMs)) <= 20L)

        // Program yükü gerçekten değiştiriyor ve bitince sabit düzeye (burada 0) dönüyor
        load.start(0, 100, listOf(LoadStep(2, 100, 2.6)))
        SystemClock.sleep(300)
        val during = procPercent()          // 0,3–2,3 sn
        SystemClock.sleep(600)              // 2,9 sn
        val afterProgram = procPercent()
        load.stop()
        check("program süreç CPU'suna yansıyor", abs(during - idle - 2 * unit) < unit && afterProgram < half,
            "basamakta %.1f, program bitince %.1f".format(during, afterProgram))

        // Yük iş parçacıkları, hangi iş parçacığı başlatırsa başlatsın, varsayılan öncelikte olmalı: boru hattıyla
        // aynı koşulda yarışırlar. (Java'da yeni iş parçacığı, kendisini oluşturanın önceliğini devralır.)
        fun loadPriorities() = Thread.getAllStackTraces().keys
            .filter { it.isAlive && Regex("edgeassist-load-\\d+").matches(it.name) }.map { it.priority }
        load.start(2, 100)
        SystemClock.sleep(200)
        val constantPriorities = loadPriorities()
        load.start(0, 100, listOf(LoadStep(2, 100, 2.0)))
        SystemClock.sleep(400)
        val scheduledPriorities = loadPriorities()
        load.stop()
        val urgent = Thread { load.start(2, 100) }.apply { priority = Thread.MAX_PRIORITY }
        urgent.start()
        urgent.join()
        SystemClock.sleep(200)
        val inheritedPriorities = loadPriorities()
        load.stop()
        check("yük iş parçacıkları varsayılan öncelikte",
            listOf(constantPriorities, scheduledPriorities, inheritedPriorities).all { it.size == 2 && it.all { p -> p == Thread.NORM_PRIORITY } },
            "sabit $constantPriorities, programlı $scheduledPriorities, yüksek öncelikli başlatıcı $inheritedPriorities")

        // Durdurulan program ilerlemez
        events.clear()
        load.start(0, 100, listOf(LoadStep(1, 100, 0.5), LoadStep(4, 100, 5.0))) { events += it }
        SystemClock.sleep(200)
        load.stop()
        SystemClock.sleep(700)
        val afterStop = procPercent()
        check("durdurulan program ilerlemiyor", events.size == 1 && afterStop < half, "geçiş ${events.size}, süreç CPU %.1f".format(afterStop))
    }
}
