package org.openhalal

import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertFalse
import org.junit.jupiter.api.Assertions.assertTrue
import org.junit.jupiter.api.Test

class EngineTest {
    @Test
    fun defaultsMatchEmptyCall() {
        val empty = OpenHalal.check()
        assertEquals("unknown", empty.verdict)
        assertTrue(empty.reasons.isEmpty())
        assertFalse(empty.certified)

        val omitted = OpenHalal.check("water, sugar, salt")
        assertEquals("no_forbidden", omitted.verdict)
    }

    @Test
    fun porkGelatinIsHaram() {
        val result = OpenHalal.check("sugar, pork gelatin")
        assertEquals("haram", result.verdict)
        assertEquals("pork gelatin", result.reasons[0].found)
        assertEquals("pork-gelatin", result.reasons[0].rule)
        assertTrue(result.reasons[0].text("en").isNotBlank())
        assertEquals(result.reasons[0].text("en"), result.reasons[0].text("missing-lang"))
    }

    @Test
    fun certifiedLabelWithoutForbiddenIsHalalCertified() {
        val result = OpenHalal.check("chicken breast, salt", listOf("en:halal"))
        assertEquals("halal_certified", result.verdict)
        assertTrue(result.certified)
    }

    @Test
    fun wineVinegarIsAnException() {
        assertEquals("no_forbidden", OpenHalal.check("water, red wine vinegar, sugar").verdict)
    }

    @Test
    fun rumFlavouringIsRewritten() {
        val result = OpenHalal.check("sucre, gélatine de porc, arôme naturel de rhum")
        assertEquals("haram", result.verdict)
        assertEquals(listOf("gelatine de porc", "rhum flavouring"), result.reasons.map { it.found })
    }

    @Test
    fun normalizeStripsAccentsAndHtml() {
        assertEquals("gelatine de porc", OpenHalal.normalize("Gélatine de porc"))
        assertEquals("schweinefleisch", OpenHalal.normalize("Schweinefleisch"))
        assertEquals(" vin  rouge", OpenHalal.normalize("_vin_ rouge"))
        assertEquals("pork", OpenHalal.normalize("pork&#32;").trim())
    }

    @Test
    fun namedE471OnTheListDropsTheSameAdditiveTag() {
        val fromText = OpenHalal.check("E471 (plant)", additives = listOf("en:e471"))
        val fromTag = OpenHalal.check("sugar", additives = listOf("en:e471"))
        assertEquals("no_forbidden", fromText.verdict)
        assertEquals("doubtful", fromTag.verdict)
    }

    @Test
    fun checkerUsesProvidedRules() {
        val checker = OpenHalal.checker(RepoFiles.read("data/rules.json"))
        assertEquals("haram", checker.check("pork").verdict)
        assertEquals(OpenHalal.normalize("Gélatine"), checker.normalize("Gélatine"))
    }

    @Test
    fun blankAndInvisibleOnlyListsAreUnknown() {
        assertEquals("unknown", OpenHalal.check(" \u00a0\ufeff\u200b ").verdict)
        assertEquals("unknown", OpenHalal.check("").verdict)
    }

    @Test
    fun lineBreakHyphenStillFindsPork() {
        val result = OpenHalal.check("Kochschin-\nken")
        assertEquals("haram", result.verdict)
    }
}
