# Contributing to OpenHalal

Thank you. Most improvements here need no programming: a missing word, a new language, a false alarm, a better explanation.

## The golden rules

1. **Never more confident than the evidence.** If an ingredient *can* be of pork or alcohol origin but the label does not say, it is `doubtful`, not `haram`. Only a certification label makes a product `halal_certified`.
2. **Every change comes with a test.** Add a case to [`tests/cases.json`](tests/cases.json), ideally copied from a real product (give the barcode in the `name`).
3. **Cite when you can.** For a ruling on an additive (E120, E471, rennet…), link a certifier or a published opinion in your pull request.

## Add a word or a language

1. Open [`data/rules.json`](data/rules.json).
2. Find the rule (`pork`, `alcohol`, `gelatin`, `meat`…) and add your word to its `pattern`, **lower-case and without accents** (`yağ` → `yag`).
3. If a word causes a false alarm (like *porcini* mushrooms or *wine vinegar*), add it to `exceptions` instead. An exception erases text, so keep it narrow: a negation ("contains no", "sans", "بدون"…) must cover only its own list item and stop at every separator (comma, line break, bracket, slash, dash, CJK or Arabic punctuation) and before "and", "with", "but"… When in doubt, let the word through: a `doubtful` or `haram` too many is better than pork or alcohol reported as `no_forbidden`.
4. If you add a language, add its translation to the `explanation` of each rule (`"tr": "..."`).
5. Add at least one test case that fails before your change and passes after.

## Check the highlighted words

In `tests/cases.json`, add optional `"found": ["gelatine de porc"]` and
`"rules": ["pork-gelatin"]` to check the exact text and rule ID for each reason.
Both runners compare each list independently, ignoring order and keeping duplicates.

Avoid `\b` next to non-ASCII letters. [Python re](https://docs.python.org/3/library/re.html)
uses Unicode word characters by default, but [JavaScript](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Regular_expressions/Word_boundary_assertion)
uses ASCII word characters even with `u`. OpenHalal sets `re.ASCII` in Python too,
so both engines miss `свинина` in `свинина, соль` with `\bсвинина\b`.
Use plain alternatives as in `pork-ar` (`خنزير|بيكون|جامبون|خنازير`).

## Run the tests

```bash
cd python && pip install pytest && python -m pytest tests     # Python
cd js && npm test                                             # JavaScript
cd dart && dart pub get && dart test                          # Dart
cd kotlin && ./gradlew test                                   # Kotlin / Java
cd swift && swift test                                        # Swift (macOS)
```

Every implementation must pass the same cases.

Validate changes to the shared rule structure and regular expressions from the repository root:

```bash
pip install jsonschema
python scripts/validate_rules.py
python -m unittest scripts/test_validate_rules.py
```

The validator needs Node.js on your path: every pattern must compile in Python and in
JavaScript (also with the strict `u` flag, so Python-only syntax such as `(?i)`, `\Z` or
`{,n}` is refused), must not match an empty string, and must find the same matches in both
engines on the texts of `tests/cases.json`. A rewrite `replace` may only use a single `{0}`.

With Node.js on your path, run `python scripts/audit_patterns.py` to check every
pattern in both engines, compiled with the flags each engine uses. It scans a long
word, repeated separators, a 100 kB ingredient list and 100 kB runs of one- and
two-letter words (the slowest shape for patterns with many alternatives) and of a repeated
"vegan" claim. Each pattern must finish each input in 100 ms or less (median
of three scans). A separate three-second timeout stops a stuck worker. CI runs
the same check with Python 3.13 and Node.js 22.

## Code changes

- Python lives in `python/openhalal/`, JavaScript in `js/engine.js`, Dart in `dart/`. Keep them in step: a change to one needs the same change to the others.
- No runtime dependencies, no network calls in the engine.
- Keep `rules.json` the single source of truth. `npm test` copies it into the JS package; CI copies it into the web demo.

## Using AI tools

You may use AI coding assistants, with three conditions:

1. **You understand and stand behind every line.** You can explain in the pull request why each word or pattern is right, and you checked it against a real label, a dictionary or a certifier, not only against the assistant's answer.
2. **You ran the tests yourself** (`python -m pytest`, `npm test`, `dart test`) and say so in the pull request.
3. **No bulk or automated pull requests.** One person, one claimed issue, one focused pull request at a time. Pull requests opened in bulk by a bot or an agent without a human claiming the issue first are closed.

Language knowledge matters more than tooling here: a wrong "no forbidden ingredient" misleads people about what they eat.

## Winter of Code Social 2026

OpenHalal takes part in [Winter of Code Social](https://woc.codesocial.tech). If you contribute through WOCS, register on their site, claim an issue by commenting on it, and mention WOCS in your pull request. The maintainers add the `wocs` label and a difficulty label (`level 1`, `level 2` or `level 3`) before merging; the level is decided by the maintainers and mentors, not by the size of the diff. Issues are never split or created just to earn points.

## Pull requests

Small and focused is best: one language or one additive per pull request. Describe a real product it fixes. Be kind in reviews: people here follow different schools and certifiers, and the rules aim to report facts (“contains gelatin of unstated origin”), not to settle debates.
