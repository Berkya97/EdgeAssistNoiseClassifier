package com.edgeassist.noiseclassifier.data.model

/**
 * Uyarlanabilir karar motorunun tek bir pencere için verdiği karar.
 *
 * @param mode seçilen yol (EDGE ya da CLOUD)
 * @param reason kararı tetikleyen kural: rtt_high, rtt_unavailable, battery_low, cpu_high, default
 * @param metrics kararın dayandığı ölçümler
 * @param decisionMicros decide() içinde geçen süre (mikrosaniye). Arka plan ölçümünde ~0;
 *        eski (senkron) davranışta ping süresini de içerir.
 */
data class AdaptiveDecision(
    val mode: ClassificationMode,
    val reason: String,
    val metrics: Metrics,
    val decisionMicros: Long
)
