"""Time full scans of the shared patterns in Python and Node.js."""

import json
import re
import subprocess
import sys
from pathlib import Path
from statistics import median
from time import perf_counter

BUDGET_MS = 100
TIMEOUT_SECONDS = 3


def inputs():
    ingredients = (
        "water, glucose syrup, cocoa butter, skimmed milk powder, emulsifier (e471), "
        "sunflower oil, turkey ham, rum flavouring, "
    )
    return {
        "long word": "gelatin" + "a" * 16_384,
        "repeated separators": "vegan" + "-" * 16_384 + "sugar",
        "100 kB list": (ingredients * (100_000 // len(ingredients) + 1))[:100_000],
        # Short words are slower than a real list for patterns with many alternatives: every word start
        # is a candidate ("s s s ..." costs alcoholic-drink about 1.7 times the 100 kB list).
        "one-letter words": "s " * 50_000,
        "other one-letter words": "m " * 50_000,
        "two-letter words": ("az " * 33_334)[:100_000],
        # Every "vegan" starts a vegan-imitation attempt that checks up to three following words for
        # alcohol: a repeated claim is its worst case (the first guard took 130 ms on "vegan-" in Python).
        "repeated claim and hyphen": ("vegan-" * 16_667)[:100_000],
        "repeated claim and space": ("vegan " * 16_667)[:100_000],
    }


def measure_python(pattern, texts):
    # Compile as python/openhalal does: ASCII classes, no IGNORECASE (the text is lower-cased
    # first). The JavaScript worker compiles with "g" like js/engine.js.
    rx = re.compile(pattern, re.ASCII)

    def scan(text):
        start = perf_counter()
        for _ in rx.finditer(text):
            pass
        return (perf_counter() - start) * 1000

    return [median(scan(text) for _ in range(3)) for text in texts]


def patterns():
    # Only the parent needs the schema validator.
    from validate_rules import PATTERN_COLLECTIONS, RULES_PATH, load_json

    rules = load_json(RULES_PATH)
    for collection in PATTERN_COLLECTIONS:
        for index, entry in enumerate(rules[collection]):
            name = f"{collection}[{index}] {entry.get('id', '')}".strip()
            yield name, entry["pattern"]


def main():
    cases = inputs()
    entries = list(patterns())
    commands = {
        "Python": [sys.executable, __file__, "--worker"],
        "JavaScript": ["node", Path(__file__).with_name("measure_pattern.js")],
    }
    # Exclude process startup and compilation from timings. A separate wall
    # timeout lets us stop a stuck regex even if the first scan never returns.
    failed = False
    for engine, command in commands.items():
        timings = {}
        for name, pattern in entries:
            payload = json.dumps([pattern, list(cases.values())])
            try:
                result = subprocess.run(
                    command, input=payload, text=True, capture_output=True,
                    timeout=TIMEOUT_SECONDS, check=True,
                )
            except subprocess.TimeoutExpired:
                print(f"{engine} {name}: timed out after {TIMEOUT_SECONDS}s", file=sys.stderr)
                failed = True
                continue
            except subprocess.CalledProcessError as error:
                print(f"{engine} {name}: {error.stderr}", file=sys.stderr)
                failed = True
                continue
            for case, ms in zip(cases, json.loads(result.stdout), strict=True):
                label = f"{name}, {case}"
                timings[label] = ms
                if ms > BUDGET_MS:
                    print(f"{engine} {label}: {ms:.2f} ms > {BUDGET_MS} ms", file=sys.stderr)
                    failed = True
        if timings:
            worst = max(timings, key=timings.get)
            print(f"{engine}: {len(timings)} scans, slowest median {timings[worst]:.2f} ms ({worst})")
    return int(failed)


if __name__ == "__main__":
    if sys.argv[1:] == ["--worker"]:
        print(json.dumps(measure_python(*json.load(sys.stdin))))
    else:
        sys.exit(main())
