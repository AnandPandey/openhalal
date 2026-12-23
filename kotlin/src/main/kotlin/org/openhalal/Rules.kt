package org.openhalal

import java.nio.charset.StandardCharsets
import java.nio.file.Files
import java.nio.file.Path
import java.util.regex.Pattern

internal data class Rule(
    val id: String,
    val level: String,
    val pattern: Pattern,
    val explanation: Map<String, String>,
)

internal data class Rewrite(
    val pattern: Pattern,
    val keep: Int?,
    val replace: String?,
)

internal data class Flavouring(
    val pattern: Pattern,
    val groups: List<Int>,
)

internal class Rules(
    val accents: Map<String, String>,
    val rules: List<Rule>,
    val exceptions: List<Pattern>,
    val rewrites: List<Rewrite>,
    val flavourings: List<Flavouring>,
    val halalLabels: Set<String>,
    val raw: Map<String, JsonValue>,
) {
    companion object {
        fun parse(text: String): Rules {
            val root = Json.parseObject(text)
            val accents = root.getValue("accents").asObject().mapValues { it.value.asString() }
            val rules = root.getValue("rules").asArray().map { item ->
                val obj = item.asObject()
                Rule(
                    id = obj.getValue("id").asString(),
                    level = obj.getValue("level").asString(),
                    pattern = RegexCompat.compile(obj.getValue("pattern").asString()),
                    explanation = obj.getValue("explanation").asObject().mapValues { it.value.asString() },
                )
            }
            val exceptions = root.getValue("exceptions").asArray().map {
                RegexCompat.compile(it.asObject().getValue("pattern").asString())
            }
            val rewrites = (root["rewrites"]?.asArray() ?: emptyList()).map { item ->
                val obj = item.asObject()
                Rewrite(
                    pattern = RegexCompat.compile(obj.getValue("pattern").asString()),
                    keep = obj["keep"]?.asInt(),
                    replace = obj["replace"]?.asString(),
                )
            }
            val flavourings = root.getValue("flavourings").asArray().map { item ->
                val obj = item.asObject()
                val group = obj.getValue("group")
                val groups = when (group) {
                    is JsonValue.Arr -> group.items.map { it.asInt() }
                    else -> listOf(group.asInt())
                }
                Flavouring(RegexCompat.compile(obj.getValue("pattern").asString()), groups)
            }
            val labels = root.getValue("halal_labels").asArray().map { it.asString() }.toSet()
            return Rules(accents, rules, exceptions, rewrites, flavourings, labels, root)
        }

        fun loadDefault(): Rules {
            val stream = Rules::class.java.classLoader.getResourceAsStream("rules.json")
            if (stream != null) {
                stream.use { return parse(it.readBytes().toString(StandardCharsets.UTF_8)) }
            }
            var dir: Path? = Path.of("").toAbsolutePath()
            repeat(8) {
                val here = dir ?: return@repeat
                val candidate = here.resolve("data").resolve("rules.json")
                if (Files.isRegularFile(candidate)) {
                    return parse(Files.readString(candidate, StandardCharsets.UTF_8))
                }
                dir = here.parent
            }
            error("rules.json not found on the classpath or in data/rules.json")
        }
    }
}
