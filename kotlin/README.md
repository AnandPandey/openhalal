# OpenHalal for Kotlin / Java

JVM implementation of the OpenHalal engine (no Android dependency). It reads the same [`data/rules.json`](../data/rules.json) as the Python and JavaScript packages and returns the same verdicts and reasons.

A product is only ever called `halal_certified` when it carries a halal certification label.

## Use

Kotlin:

```kotlin
import org.openhalal.OpenHalal

val result = OpenHalal.check("sucre, gélatine de porc, arôme naturel de rhum")
result.verdict                 // "haram"
result.reasons.map { it.found } // ["gelatine de porc", "rhum flavouring"]
result.reasons[0].text("fr")   // "Gélatine de porc."

OpenHalal.check("chicken breast, salt", labels = listOf("en:halal")).verdict
// "halal_certified"
```

Java:

```java
import org.openhalal.OpenHalal;
import org.openhalal.Result;
import java.util.List;

Result pork = OpenHalal.check("sugar, pork gelatin");
pork.getVerdict();  // "haram"

Result certified = OpenHalal.check(
    "chicken breast, salt",
    List.of("en:halal"),
    List.of(),
    List.of()
);
certified.getVerdict();  // "halal_certified"
```

`check` defaults: empty ingredient string and empty label, additive and tag lists. From Java, `OpenHalal.check("…")` uses those defaults through `@JvmOverloads`.

```kotlin
OpenHalal.check(
    ingredients,
    labels = listOf("en:halal"),
    additives = listOf("en:e471"),
    tags = listOf("en:pork-gelatin"),
)
```

`normalize(text)` is the same lower-casing and accent stripping as `js/engine.js`.

## Build and test

Needs JDK 17 or newer.

```bash
cd kotlin
./gradlew test
```

The test suite runs every case in [`tests/cases.json`](../tests/cases.json) against [`data/rules.json`](../data/rules.json), plus unit tests for API defaults, Java interop, and regex compatibility.

From the repository root, the Python and JavaScript suites stay:

```bash
cd python && python -m pytest tests
cd js && npm test
```

## Pipeline

The engine follows `js/engine.js` step by step:

1. **normalize** — HTML entities, accent map, NFKC, `İ` → `i`, lower case, underscores to spaces, Arabic E-numbers, mixed Latin/Cyrillic look-alikes
2. **exceptions** — erase known false alarms (wine vinegar, alcohol-free, …)
3. **rewrites** — vegan imitations, meat flavourings, root beer, …
4. **flavourings** — alcohol flavourings become `arome_alcool_…` markers
5. **rules** — match every rule in `rules.json`
6. **dedupe** — keep the longest match at each level, then drop a generic gelatin or collagen doubt when a more precise haram finding is present
7. **verdict** — `haram` > `halal_certified` > `unknown` > `doubtful` > `no_forbidden`

Invisible characters and line-break hyphens are read twice (joined and as printed), as in the JavaScript engine.

## Regex adaptations

`java.util.regex` is close to JavaScript, but not identical. The port keeps the shared patterns and documents every compile-time change.

### Flags: default Java, not `UNICODE_CHARACTER_CLASS`

Issue #22 suggested `Pattern.UNICODE_CASE | Pattern.UNICODE_CHARACTER_CLASS`. This port does **not** use those flags:

| Construct | JavaScript (`js/engine.js`, no `u`) | Python (`re.ASCII`) | Java default | Java `UNICODE_CHARACTER_CLASS` |
|---|---|---|---|---|
| `\w` | `[A-Za-z0-9_]` | ASCII | `[A-Za-z0-9_]` | Unicode letters, digits, `_` |
| `\b` | ASCII word boundary | ASCII | ASCII | Unicode word boundary |
| `\d` | `[0-9]` | `[0-9]` | `[0-9]` | Unicode digits, including `١` |
| `\s` | Unicode whitespace | ASCII (`re.ASCII`) | ASCII | Unicode whitespace |

`UNICODE_CASE` only matters with `CASE_INSENSITIVE`. The text is already lower-cased, and the JavaScript engine compiles with `'g'` only, so the Kotlin port compiles with default flags.

Non-Latin `\b` check, matching `js/engine.js` and [CONTRIBUTING.md](../CONTRIBUTING.md):

| Text | JS `\bсвинина\b` | Java default `\b` | Java `UNICODE_CHARACTER_CLASS` `\b` |
|---|---|---|---|
| `свинина, соль` | no match | no match | **match** |
| `pork, salt` with `\bpork\b` | match | match | match |
| `خنزير, ملح` | Arabic rules do not use `\b` next to Arabic letters | same | would change `\b` if a pattern used it |
| `豚肉、塩` | CJK rules do not use `\b` next to CJK letters | same | same issue |

Using `UNICODE_CHARACTER_CLASS` would make `\bсвинина\b` match, which JavaScript does not. Shared rules already avoid `\b` next to non-ASCII letters (`pork-ar` uses plain alternatives). The Kotlin engine keeps ASCII `\b` so those cases stay aligned.

Lookahead and fixed-width lookbehind compile unchanged. All 146 patterns in the current `rules.json` compile on the JVM.

### `$` → `\z`

JavaScript `$` (no `m` flag) matches only at the end of the input. Java `$` also matches *before* a final line terminator, so `foo$` matches `"foo\n"` in Java and not in JavaScript. After `normalize`, ingredient lists can still end with `\n`.

At compile time, every unescaped `$` outside a character class is rewritten to `\z` (end of input). `$` inside `[…]` and `\$` are left alone. This is an engine adaptation; `data/rules.json` is unchanged.

### Other Java / JavaScript notes

- Replacement strings: captured rewrite and flavouring text is inserted with `Matcher.quoteReplacement`, so `$` or `\` in a label cannot be read as a group reference.
- `String.trim()` in Java only strips characters `<= U+0020`. Match `found` values use a JavaScript-style trim (including NBSP and BOM).
- Empty-list detection uses the JavaScript `\s` set, not Java `\s`, because the original (un-normalized) ingredient string is tested.
- The Arabic E-number pattern in `js/engine.js` is compiled with the `u` flag. It does not use `\w`, `\d`, `\b` or `\s`, so default Java flags match the same text.

## Licence

MIT, like the rest of OpenHalal.
