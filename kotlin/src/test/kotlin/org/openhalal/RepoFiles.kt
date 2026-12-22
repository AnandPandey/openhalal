package org.openhalal

import java.nio.charset.StandardCharsets
import java.nio.file.Files
import java.nio.file.Path

internal object RepoFiles {
    fun root(): Path {
        var dir: Path? = Path.of("").toAbsolutePath()
        repeat(8) {
            val here = dir ?: return@repeat
            if (Files.isRegularFile(here.resolve("data/rules.json")) &&
                Files.isRegularFile(here.resolve("tests/cases.json"))
            ) {
                return here
            }
            dir = here.parent
        }
        error("could not find the repository root from ${Path.of("").toAbsolutePath()}")
    }

    fun read(relative: String): String =
        Files.readString(root().resolve(relative), StandardCharsets.UTF_8)

    fun cases(): List<Map<String, JsonValue>> =
        Json.parse(read("tests/cases.json")).asArray().map { it.asObject() }

    fun strings(case: Map<String, JsonValue>, key: String): List<String> =
        case[key]?.asArray()?.map { it.asString() } ?: emptyList()
}
