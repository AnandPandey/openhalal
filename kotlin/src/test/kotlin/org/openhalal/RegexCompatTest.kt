package org.openhalal

import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertFalse
import org.junit.jupiter.api.Assertions.assertTrue
import org.junit.jupiter.api.Test
import java.util.regex.Pattern

class RegexCompatTest {
    @Test
    fun dollarAnchorDoesNotMatchBeforeAFinalNewline() {
        val adapted = RegexCompat.compile("foo$")
        assertTrue(adapted.matcher("foo").find())
        assertFalse(adapted.matcher("foo\n").find())
        assertTrue(Pattern.compile("foo$").matcher("foo\n").find())
    }

    @Test
    fun dollarInsideLookaheadAndClassIsHandled() {
        assertEquals("(?=\\z|[\\s])", RegexCompat.adapt("(?=$|[\\s])"))
        assertEquals("[\\d$]", RegexCompat.adapt("[\\d$]"))
        assertEquals("foo\\$", RegexCompat.adapt("foo\\$"))
        assertEquals("[]$]", RegexCompat.adapt("[]$]"))
        assertEquals("[abc]\\z", RegexCompat.adapt("[abc]$"))
    }

    @Test
    fun defaultWordBoundaryMatchesJavascriptOnNonLatinText() {
        val cyrillic = "свинина, соль"
        assertFalse(Pattern.compile("\\bсвинина\\b").matcher(cyrillic).find())
        assertTrue(
            Pattern.compile("\\bсвинина\\b", Pattern.UNICODE_CHARACTER_CLASS).matcher(cyrillic).find(),
        )
        assertFalse(OpenHalal.normalize(cyrillic).contains("pork"))
        // JS and this port both miss \b next to Cyrillic; pork-ar avoids \b for that reason.
        assertEquals("haram", OpenHalal.check("свинина, соль").verdict)
    }

    @Test
    fun asciiWordBoundaryStillFindsLatinPork() {
        assertTrue(Pattern.compile("\\bpork\\b").matcher("pork, salt").find())
        assertEquals("haram", OpenHalal.check("pork, salt").verdict)
        assertEquals("no_forbidden", OpenHalal.check("porcini mushrooms, salt").verdict)
    }

    @Test
    fun arabicAndCjkBoundariesMatchSharedRules() {
        assertEquals("haram", OpenHalal.check("خنزير, ملح").verdict)
        assertEquals("haram", OpenHalal.check("豚肉、塩").verdict)
        assertEquals("doubtful", OpenHalal.check("إي 471").verdict)
    }

    @Test
    fun everySharedPatternCompilesAfterAdaptation() {
        val rules = Json.parseObject(RepoFiles.read("data/rules.json"))
        val collections = listOf("rules", "exceptions", "rewrites", "flavourings")
        var count = 0
        for (name in collections) {
            for (item in rules.getValue(name).asArray()) {
                val pattern = item.asObject().getValue("pattern").asString()
                RegexCompat.compile(pattern)
                count++
            }
        }
        assertTrue(count > 100, "only $count patterns read")
    }

    @Test
    fun unicodeFlagsWouldDivergeFromJavascriptWordBoundaries() {
        val text = "свинина"
        val ascii = Pattern.compile("\\bсвинина\\b")
        val unicode = Pattern.compile(
            "\\bсвинина\\b",
            Pattern.UNICODE_CASE or Pattern.UNICODE_CHARACTER_CLASS,
        )
        assertFalse(ascii.matcher(text).find())
        assertTrue(unicode.matcher(text).find())
    }
}
