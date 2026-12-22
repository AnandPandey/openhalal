package org.openhalal

/**
 * Explainable halal screening of food ingredient lists.
 *
 * Reads the shared [data/rules.json]. A product is only called halal when it carries a
 * halal certification label.
 */
object OpenHalal {
    const val VERSION: String = "0.4.3"

    @JvmField
    val VERDICTS: List<String> = Engine.VERDICTS

    private val defaultEngine: Engine by lazy { Engine(Rules.loadDefault()) }
    private val defaultRules: Rules by lazy { Rules.loadDefault() }

    /** Parsed rules.json, for callers that need the raw tables. */
    @JvmStatic
    fun rules(): Map<String, Any?> = jsonToJava(defaultRules.raw)

    /**
     * Screen one product.
     *
     * @param ingredients the ingredient list as printed (any supported language)
     * @param labels Open Food Facts label tags, e.g. `["en:halal"]`
     * @param additives additive tags, e.g. `["en:e471"]`
     * @param tags Open Food Facts normalized ingredient tags, e.g. `["en:pork-gelatin"]`
     */
    @JvmStatic
    @JvmOverloads
    fun check(
        ingredients: String? = "",
        labels: Collection<String>? = emptyList(),
        additives: Collection<String>? = emptyList(),
        tags: Collection<String>? = emptyList(),
    ): Result = defaultEngine.check(
        ingredients ?: "",
        labels?.toList() ?: emptyList(),
        additives?.toList() ?: emptyList(),
        tags?.toList() ?: emptyList(),
    )

    /** Lower-case and strip accents, matching js/engine.js `normalize`. */
    @JvmStatic
    fun normalize(text: String?): String = defaultEngine.normalize(text ?: "")

    /** Build a checker from an explicit rules.json document. */
    @JvmStatic
    fun checker(rulesJson: String): Checker = Checker(Rules.parse(rulesJson))

    private fun jsonToJava(value: Map<String, JsonValue>): Map<String, Any?> =
        value.mapValues { jsonToJava(it.value) }

    private fun jsonToJava(value: JsonValue): Any? = when (value) {
        is JsonValue.Obj -> value.fields.mapValues { jsonToJava(it.value) }
        is JsonValue.Arr -> value.items.map { jsonToJava(it) }
        is JsonValue.Str -> value.value
        is JsonValue.Num -> value.value.toDoubleOrNull() ?: value.value
        is JsonValue.Bool -> value.value
        JsonValue.Null -> null
    }
}

/** Checker bound to one rules.json document, like `createChecker` in js/engine.js. */
class Checker internal constructor(rules: Rules) {
    private val engine = Engine(rules)

    @JvmOverloads
    fun check(
        ingredients: String? = "",
        labels: Collection<String>? = emptyList(),
        additives: Collection<String>? = emptyList(),
        tags: Collection<String>? = emptyList(),
    ): Result = engine.check(
        ingredients ?: "",
        labels?.toList() ?: emptyList(),
        additives?.toList() ?: emptyList(),
        tags?.toList() ?: emptyList(),
    )

    fun normalize(text: String?): String = engine.normalize(text ?: "")
}
