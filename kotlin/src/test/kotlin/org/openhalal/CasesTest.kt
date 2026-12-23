package org.openhalal

import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.DynamicTest
import org.junit.jupiter.api.TestFactory

class CasesTest {
    @TestFactory
    fun everySharedCase(): List<DynamicTest> {
        val cases = RepoFiles.cases()
        check(cases.isNotEmpty()) { "tests/cases.json is empty" }
        return cases.mapIndexed { index, case ->
            val name = case.getValue("name").asString()
            DynamicTest.dynamicTest("${index + 1} $name") {
                val result = OpenHalal.check(
                    case["ingredients"]?.asString() ?: "",
                    RepoFiles.strings(case, "labels"),
                    RepoFiles.strings(case, "additives"),
                    RepoFiles.strings(case, "tags"),
                )
                val detail = result.toMap().toString()
                assertEquals(case.getValue("expect").asString(), result.verdict, detail)
                case["reasons"]?.let { expected ->
                    assertEquals(expected.asInt(), result.reasons.size, detail)
                }
                case["found"]?.let { expected ->
                    assertEquals(
                        expected.asArray().map { it.asString() }.sorted(),
                        result.reasons.map { it.found }.sorted(),
                        detail,
                    )
                }
                case["rules"]?.let { expected ->
                    assertEquals(
                        expected.asArray().map { it.asString() }.sorted(),
                        result.reasons.map { it.rule }.sorted(),
                        detail,
                    )
                }
            }
        }
    }
}
