package com.edgeassist.noiseclassifier.adaptive

import android.os.SystemClock
import android.util.Log
import com.edgeassist.noiseclassifier.config.LoadStep

/**
 * Yapay CPU yükü (ölçümler için). [Level.threads] iş parçacığı, her [PERIOD_MS] ms'lik dilimin
 * [Level.dutyPercent] kadarında meşgul döngü çalıştırır, kalanında uyur. Süreler duvar saatiyledir.
 *
 * İş parçacıkları varsayılan önceliktedir; boru hattı iş parçacığıyla aynı koşulda CPU için
 * yarışır. Düzey her log satırına yazılır; gerçekleşen yük proc_cpu_pct sütunundan görülür.
 *
 * Yük kayıt boyunca sabit olabilir ya da bir programla ([LoadStep] listesi) kayıt içinde değişebilir.
 */
class CpuLoadGenerator {

    /** İstenen yük düzeyi. */
    data class Level(val threads: Int, val dutyPercent: Int)

    /**
     * Yük programındaki bir geçiş. [index] basamağın sırasıdır (0'dan); basamak sayısına eşitse program
     * bitmiş ve sabit düzeye dönülmüştür. Süreler programın başlangıcına göredir; [wallMs] telefonun saatidir.
     */
    data class Transition(
        val index: Int,
        val level: Level,
        val plannedOffsetMs: Long,
        val actualOffsetMs: Long,
        val wallMs: Long
    )

    companion object {
        private const val TAG = "NoiseClassifier"
        private const val PERIOD_MS = 100L
    }

    private val lock = Any()
    private var workers: List<Worker> = emptyList()
    private var scheduler: Scheduler? = null

    /** Şu an istenen düzey; program çalışırken basamakla birlikte değişir. Durdurulunca son değerinde kalır. */
    @Volatile
    var level = Level(0, 100)
        private set

    /**
     * [schedule] boşsa yük [threads] / [dutyPercent] düzeyinde sabit kalır. Doluysa basamaklar sırayla uygulanır
     * ve sonuncusu bitince bu sabit düzeye dönülür. Geçiş anları başlangıca göre hesaplanır (kayma birikmez);
     * her geçiş [onTransition] ile, program iş parçacığından bildirilir.
     */
    fun start(
        threads: Int,
        dutyPercent: Int,
        schedule: List<LoadStep> = emptyList(),
        onTransition: (Transition) -> Unit = {}
    ) {
        synchronized(lock) {
            stopLocked()
            val base = Level(threads, dutyPercent.coerceIn(1, 100))
            if (schedule.isEmpty()) {
                applyLocked(base)
            } else {
                level = Level(schedule[0].threads, schedule[0].dutyPercent)
                scheduler = Scheduler(base, schedule, onTransition).also { it.start() }
            }
        }
    }

    fun stop() {
        synchronized(lock) { stopLocked() }
    }

    private fun stopLocked() {
        scheduler?.let { it.running = false; it.interrupt() }
        scheduler = null
        stopWorkersLocked()
    }

    private fun stopWorkersLocked() {
        workers.forEach { it.running = false; it.interrupt() }
        workers = emptyList()
    }

    private fun applyLocked(target: Level) {
        stopWorkersLocked()
        workers = List(target.threads) { i -> Worker(i, target.threads, target.dutyPercent) }
        workers.forEach { it.start() }
        level = target
        Log.d(TAG, "CPU load: ${target.threads} threads, duty=${target.dutyPercent}%")
    }

    /** Basamakları zamanında uygular. Kendisi yük üretmez: geçişler arasında uyur. */
    private inner class Scheduler(
        private val base: Level,
        private val steps: List<LoadStep>,
        private val onTransition: (Transition) -> Unit
    ) : Thread("edgeassist-load-schedule") {

        @Volatile var running = true
        private val startNs = SystemClock.elapsedRealtimeNanos()

        init {
            isDaemon = true
            // Geçiş, yük iş parçacıklarıyla yarışırken gecikmesin (yalnızca basamak değişirken çalışır).
            priority = MAX_PRIORITY
        }

        override fun run() {
            try {
                var plannedNs = 0L
                for (index in 0..steps.size) {
                    val transition = synchronized(lock) {
                        if (!running) return
                        val target = if (index < steps.size) Level(steps[index].threads, steps[index].dutyPercent) else base
                        applyLocked(target)
                        Transition(
                            index, target, plannedNs / 1_000_000L,
                            (SystemClock.elapsedRealtimeNanos() - startNs) / 1_000_000L, System.currentTimeMillis()
                        )
                    }
                    onTransition(transition)
                    if (index == steps.size) return
                    plannedNs += (steps[index].seconds * 1e9).toLong()
                    while (true) {
                        val left = startNs + plannedNs - SystemClock.elapsedRealtimeNanos()
                        if (left <= 0L) break
                        sleep(left / 1_000_000L, (left % 1_000_000L).toInt())
                    }
                }
            } catch (_: InterruptedException) {
                // durduruldu
            }
        }
    }

    private class Worker(private val index: Int, private val total: Int, private val duty: Int) :
        Thread("edgeassist-load-$index") {

        @Volatile var running = true
        @Volatile private var sink = 0.0

        init {
            isDaemon = true
            // Yeni iş parçacığı oluşturanın önceliğini devralır; program iş parçacığı yüksek önceliklidir.
            // Yük her zaman varsayılan öncelikte çalışmalı (boru hattıyla aynı koşul).
            priority = NORM_PRIORITY
        }

        override fun run() {
            val periodNs = PERIOD_MS * 1_000_000L
            val busyNs = periodNs * duty / 100
            try {
                // Dilimler üst üste binmesin diye başlangıçlar döneme yayılır.
                if (duty < 100) sleep(PERIOD_MS * index / total)
                var x = 1.0 + index
                while (running) {
                    val start = System.nanoTime()
                    while (running && System.nanoTime() - start < busyNs) {
                        repeat(1000) { x = x * 1.0000001 + 1e-9 }
                        if (x > 1e6) x = 1.0
                    }
                    sink = x
                    val restNs = periodNs - (System.nanoTime() - start)
                    if (duty < 100 && restNs > 0L) sleep(restNs / 1_000_000L, (restNs % 1_000_000L).toInt())
                }
            } catch (_: InterruptedException) {
                // durduruldu
            }
        }
    }
}
