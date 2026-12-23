package org.openhalal

import java.util.regex.Pattern

/**
 * Compile [data/rules.json] patterns for java.util.regex so they match js/engine.js.
 *
 * Adaptations (see kotlin/README.md):
 * - Patterns compile with default flags. UNICODE_CHARACTER_CLASS would make `\b`, `\w`,
 *   `\d` and `\s` Unicode-aware, while JavaScript (no `u` flag) and Python (`re.ASCII`)
 *   keep them ASCII. Default Java `\w` is `[A-Za-z0-9_]`, the same as those engines.
 * - Unescaped `$` outside a character class is rewritten to `\z`. Java `$` also matches
 *   before a final line terminator; JavaScript `$` (no `m` flag) matches only at the
 *   end of the input.
 */
internal object RegexCompat {
    fun compile(pattern: String): Pattern = Pattern.compile(adapt(pattern))

    fun adapt(pattern: String): String {
        val out = StringBuilder(pattern.length + 8)
        var i = 0
        var inClass = false
        var classStart = -1
        while (i < pattern.length) {
            val c = pattern[i]
            when {
                c == '\\' && i + 1 < pattern.length -> {
                    out.append(c).append(pattern[i + 1])
                    i += 2
                }
                !inClass && c == '[' -> {
                    inClass = true
                    classStart = i
                    out.append(c)
                    i++
                    if (i < pattern.length && pattern[i] == '^') {
                        out.append('^')
                        i++
                    }
                    // A ']' immediately after '[' or '[^' is a literal.
                    if (i < pattern.length && pattern[i] == ']') {
                        out.append(']')
                        i++
                    }
                }
                inClass && c == ']' -> {
                    inClass = false
                    classStart = -1
                    out.append(c)
                    i++
                }
                !inClass && c == '$' -> {
                    out.append("\\z")
                    i++
                }
                else -> {
                    out.append(c)
                    i++
                }
            }
        }
        if (inClass) error("unterminated character class in pattern starting at $classStart")
        return out.toString()
    }
}
