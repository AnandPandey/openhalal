package org.openhalal

/** One matched ingredient, with the rule that fired. */
data class Reason(
    val level: String,
    val found: String,
    val rule: String,
    val explanation: Map<String, String>,
) {
    /** Explanation in [lang], or English when that language is missing. */
    @JvmOverloads
    fun text(lang: String = "en"): String = explanation[lang] ?: explanation.getValue("en")
}

/** Screening result: a verdict and the reasons that produced it. */
data class Result(
    val verdict: String,
    val reasons: List<Reason>,
    val certified: Boolean,
) {
    /** Distinct matched words, in reason order. */
    val found: List<String>
        get() = reasons.map { it.found }.distinct()

    @JvmOverloads
    fun toMap(lang: String = "en"): Map<String, Any> = mapOf(
        "verdict" to verdict,
        "certified" to certified,
        "reasons" to reasons.map {
            mapOf(
                "level" to it.level,
                "found" to it.found,
                "rule" to it.rule,
                "explanation" to it.text(lang),
            )
        },
    )
}
