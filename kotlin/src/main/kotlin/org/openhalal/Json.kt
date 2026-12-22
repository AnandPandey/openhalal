package org.openhalal

/**
 * Minimal JSON reader for rules.json and tests/cases.json.
 * The engine has no runtime dependencies, matching the Python and JavaScript packages.
 */
internal sealed class JsonValue {
    class Obj(val fields: Map<String, JsonValue>) : JsonValue()
    class Arr(val items: List<JsonValue>) : JsonValue()
    class Str(val value: String) : JsonValue()
    class Num(val value: String) : JsonValue()
    class Bool(val value: Boolean) : JsonValue()
    data object Null : JsonValue()

    fun asObject(): Map<String, JsonValue> = (this as? Obj)?.fields
        ?: error("expected JSON object")

    fun asArray(): List<JsonValue> = (this as? Arr)?.items
        ?: error("expected JSON array")

    fun asString(): String = (this as? Str)?.value
        ?: error("expected JSON string")

    fun asInt(): Int = when (this) {
        is Num -> value.toInt()
        else -> error("expected JSON number")
    }

    fun opt(key: String): JsonValue? = (this as? Obj)?.fields?.get(key)

    fun req(key: String): JsonValue = opt(key) ?: error("missing JSON key: $key")
}

internal object Json {
    fun parse(text: String): JsonValue = Parser(text).parseValue()

    fun parseObject(text: String): Map<String, JsonValue> = parse(text).asObject()

    private class Parser(private val text: String) {
        private var i = 0

        fun parseValue(): JsonValue {
            skipWs()
            val value = readValue()
            skipWs()
            if (i != text.length) error("trailing JSON content at $i")
            return value
        }

        private fun readValue(): JsonValue {
            skipWs()
            if (i >= text.length) error("unexpected end of JSON")
            return when (val c = text[i]) {
                '{' -> readObject()
                '[' -> readArray()
                '"' -> JsonValue.Str(readString())
                't' -> readLiteral("true", JsonValue.Bool(true))
                'f' -> readLiteral("false", JsonValue.Bool(false))
                'n' -> readLiteral("null", JsonValue.Null)
                '-', in '0'..'9' -> readNumber()
                else -> error("unexpected JSON character '$c' at $i")
            }
        }

        private fun readObject(): JsonValue.Obj {
            expect('{')
            val fields = linkedMapOf<String, JsonValue>()
            skipWs()
            if (peek('}')) {
                i++
                return JsonValue.Obj(fields)
            }
            while (true) {
                skipWs()
                val key = readString()
                skipWs()
                expect(':')
                fields[key] = readValue()
                skipWs()
                when {
                    peek(',') -> i++
                    peek('}') -> {
                        i++
                        return JsonValue.Obj(fields)
                    }
                    else -> error("expected ',' or '}' at $i")
                }
            }
        }

        private fun readArray(): JsonValue.Arr {
            expect('[')
            val items = mutableListOf<JsonValue>()
            skipWs()
            if (peek(']')) {
                i++
                return JsonValue.Arr(items)
            }
            while (true) {
                items += readValue()
                skipWs()
                when {
                    peek(',') -> i++
                    peek(']') -> {
                        i++
                        return JsonValue.Arr(items)
                    }
                    else -> error("expected ',' or ']' at $i")
                }
            }
        }

        private fun readString(): String {
            expect('"')
            val out = StringBuilder()
            while (i < text.length) {
                when (val c = text[i++]) {
                    '"' -> return out.toString()
                    '\\' -> out.append(readEscape())
                    else -> {
                        if (c.code < 0x20) error("unescaped control character in JSON string")
                        out.append(c)
                    }
                }
            }
            error("unterminated JSON string")
        }

        private fun readEscape(): Char {
            if (i >= text.length) error("unterminated JSON escape")
            return when (val c = text[i++]) {
                '"', '\\', '/' -> c
                'b' -> '\b'
                'f' -> '\u000c'
                'n' -> '\n'
                'r' -> '\r'
                't' -> '\t'
                'u' -> {
                    if (i + 4 > text.length) error("truncated JSON unicode escape")
                    val hex = text.substring(i, i + 4)
                    i += 4
                    hex.toInt(16).toChar()
                }
                else -> error("invalid JSON escape '\\$c'")
            }
        }

        private fun readNumber(): JsonValue.Num {
            val start = i
            if (peek('-')) i++
            if (peek('0')) {
                i++
            } else {
                if (i >= text.length || text[i] !in '1'..'9') error("invalid JSON number at $start")
                while (i < text.length && text[i] in '0'..'9') i++
            }
            if (peek('.')) {
                i++
                if (i >= text.length || text[i] !in '0'..'9') error("invalid JSON fraction at $start")
                while (i < text.length && text[i] in '0'..'9') i++
            }
            if (i < text.length && (text[i] == 'e' || text[i] == 'E')) {
                i++
                if (i < text.length && (text[i] == '+' || text[i] == '-')) i++
                if (i >= text.length || text[i] !in '0'..'9') error("invalid JSON exponent at $start")
                while (i < text.length && text[i] in '0'..'9') i++
            }
            return JsonValue.Num(text.substring(start, i))
        }

        private fun readLiteral(literal: String, value: JsonValue): JsonValue {
            if (!text.startsWith(literal, i)) error("invalid JSON literal at $i")
            i += literal.length
            return value
        }

        private fun skipWs() {
            while (i < text.length && text[i] in " \t\n\r") i++
        }

        private fun expect(c: Char) {
            if (!peek(c)) error("expected '$c' at $i")
            i++
        }

        private fun peek(c: Char): Boolean = i < text.length && text[i] == c
    }
}
