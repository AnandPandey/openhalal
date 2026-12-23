"""Validate the shared OpenHalal rules and their regular expressions.

Every pattern runs in two engines, Python re (python/openhalal) and JavaScript RegExp (js/engine.js),
so a pattern must compile in both and match the same text in both. Python accepts syntax that
JavaScript rejects ((?i), possessive or atomic groups, (?P<name>...), (?#...)) and syntax that plain
JavaScript reads as literal text (\\Z, \\A, {,n}). The patterns are therefore also compiled by Node.js,
with the strict "u" flag and with the flags of js/engine.js, and both engines are run on a corpus made
from tests/cases.json: any difference in the matches is an error.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import unicodedata
from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import Any

try:
    from jsonschema import Draft202012Validator
except ModuleNotFoundError as error:  # pragma: no cover - exercised before this module loads
    raise SystemExit("Install the validator with: pip install jsonschema") from error


ROOT = Path(__file__).resolve().parents[1]
RULES_PATH = ROOT / "data" / "rules.json"
SCHEMA_PATH = ROOT / "data" / "rules.schema.json"
CASES_PATH = ROOT / "tests" / "cases.json"
JS_CHECKER = Path(__file__).resolve().with_name("check_patterns.js")
PATTERN_COLLECTIONS = ("rules", "rewrites", "exceptions", "flavourings")
# The flags of python/openhalal: ASCII classes, like JavaScript without the "u" flag.
PYTHON_FLAGS = re.ASCII
NODE_TIMEOUT_SECONDS = 120
# Texts that are not ingredient lists but must not be matched by an empty pattern either.
EXTRA_CORPUS = ("", " ", "water, sugar, salt", "sugar\n", "salt\r\nsugar", "e471, e120")


def load_json(path: Path) -> Any:
    with path.open(encoding="utf-8") as source:
        return json.load(source)


def format_path(parts: Iterable[str | int]) -> str:
    path = "$"
    for part in parts:
        path += f"[{part}]" if isinstance(part, int) else f".{part}"
    return path


def _entries(document: dict[str, Any]):
    for collection in PATTERN_COLLECTIONS:
        entries = document.get(collection)
        if not isinstance(entries, Sequence) or isinstance(entries, (str, bytes)):
            continue
        for index, entry in enumerate(entries):
            if isinstance(entry, dict) and isinstance(entry.get("pattern"), str):
                yield collection, index, entry


def _normalize(text: str, accents: dict[str, str]) -> str:
    # The same steps as normalize() in both engines, minus HTML entities and Latin/Cyrillic mixing.
    text = "".join(accents.get(c, c) for c in text)
    text = unicodedata.normalize("NFKC", text).replace("İ", "i").lower()
    return "".join(accents.get(c, c) for c in text).replace("_", " ")


def build_corpus(document: dict[str, Any]) -> list[str]:
    """Texts both engines are run on: the test cases as the engines see them, and a few edge cases."""
    accents = document.get("accents")
    if not isinstance(accents, dict):
        accents = {}
    texts = list(EXTRA_CORPUS)
    try:
        cases = load_json(CASES_PATH)
    except (OSError, json.JSONDecodeError):
        cases = []
    for case in cases if isinstance(cases, list) else []:
        if isinstance(case, dict) and isinstance(case.get("ingredients"), str):
            text = _normalize(case["ingredients"], accents)
            # Python's $ also matches before a final line break, JavaScript's does not.
            texts += [text, text + "\n"]
    return list(dict.fromkeys(texts))


def _python_matches(rx: re.Pattern, corpus: list[str]) -> dict[str, list[str]]:
    matches = {}
    for index, text in enumerate(corpus):
        found = [m.group(0) for m in rx.finditer(text)]
        if found:
            matches[str(index)] = found
    return matches


def _run_node(patterns: list[str], corpus: list[str]) -> list[dict[str, Any]] | str:
    node = shutil.which("node")
    if node is None:
        return "Node.js was not found: install it to check that the patterns work in JavaScript too"
    try:
        result = subprocess.run(
            [node, str(JS_CHECKER)], input=json.dumps([patterns, corpus]), text=True, encoding="utf-8",
            capture_output=True, timeout=NODE_TIMEOUT_SECONDS, check=True,
        )
        return json.loads(result.stdout)
    except subprocess.TimeoutExpired:
        return f"the JavaScript check timed out after {NODE_TIMEOUT_SECONDS} s"
    except (subprocess.CalledProcessError, json.JSONDecodeError) as error:
        return f"the JavaScript check failed: {getattr(error, 'stderr', '') or error}"


def _group_errors(collection: str, entry: dict[str, Any], groups: int) -> list[str]:
    errors = []
    if collection == "rewrites":
        keep = entry.get("keep")
        if isinstance(keep, int) and keep > groups:
            errors.append(f"keep: group {keep} does not exist, the pattern has {groups} group(s)")
        replace = entry.get("replace")
        if isinstance(replace, str):
            # Python fills the template with str.format, JavaScript replaces one "{0}": only a single
            # "{0}" means the same thing to both.
            if replace.count("{0}") > 1 or "{" in replace.replace("{0}", "") or "}" in replace.replace("{0}", ""):
                errors.append('replace: the only placeholder allowed is a single "{0}", and no other { or }')
    if collection == "flavourings":
        group = entry.get("group")
        for g in group if isinstance(group, list) else [group]:
            if isinstance(g, int) and g > groups:
                errors.append(f"group: group {g} does not exist, the pattern has {groups} group(s)")
    return errors


def _short(text: str) -> str:
    return repr(text if len(text) <= 80 else text[:77] + "...")


def _has_non_ascii_boundary(pattern: str) -> bool:
    # Skip escaped backslashes and character classes, where \b means backspace.
    # Scan once so even unterminated character classes stay linear.
    in_class = False
    pos = 0
    while pos < len(pattern):
        char = pattern[pos]
        if char != "\\":
            if char == "[":
                in_class = True
            elif char == "]":
                in_class = False
            pos += 1
            continue

        # Consume the escape as a pair, including escaped brackets and backslashes.
        start = pos
        pos += 2
        if in_class or not pattern.startswith(r"\b", start):
            continue
        for i in (start - 1, pos):
            if 0 <= i < len(pattern) and not pattern[i].isascii() and pattern[i].isalpha():
                return True
    return False


def pattern_errors(document: dict[str, Any]) -> list[str]:
    """Errors in the patterns: Python syntax, JavaScript syntax, empty matches, and Python/JS differences."""
    errors = []
    entries = list(_entries(document))
    corpus = build_corpus(document)
    compiled = []
    for collection, index, entry in entries:
        where = f"$.{collection}[{index}]"
        try:
            rx = re.compile(entry["pattern"], PYTHON_FLAGS)
        except re.error as error:
            errors.append(f"{where}.pattern: invalid regular expression: {error}")
            continue
        if _has_non_ascii_boundary(entry["pattern"]):
            errors.append(
                f"{where}.pattern: \\b next to a non-ASCII letter: JavaScript uses ASCII word "
                "boundaries even with 'u'. Use plain alternatives like pork-ar (خنزير|بيكون|جامبون|خنازير)."
            )
        errors.extend(f"{where}.{message}" for message in _group_errors(collection, entry, rx.groups))
        compiled.append((where, entry["pattern"], rx))

    if not compiled:
        return errors
    js = _run_node([pattern for _, pattern, _ in compiled], corpus)
    if isinstance(js, str):
        return [*errors, f"$: {js}"]

    for (where, _, rx), js_result in zip(compiled, js):
        if "error" in js_result:
            errors.append(f"{where}.pattern: not portable to JavaScript: {js_result['error']}")
            continue
        py_matches = _python_matches(rx, corpus)
        empty = next((corpus[int(i)] for i, found in py_matches.items() if "" in found), None)
        if empty is None:
            empty = next((corpus[int(i)] for i, found in js_result["matches"].items() if "" in found), None)
        if empty is not None:
            # An empty match is found everywhere: a rule would call every product haram.
            errors.append(f"{where}.pattern: matches an empty string (in {_short(empty)})")
            continue
        if py_matches != js_result["matches"]:
            index = next(i for i in sorted(set(py_matches) | set(js_result["matches"]), key=int)
                         if py_matches.get(i) != js_result["matches"].get(i))
            errors.append(
                f"{where}.pattern: Python and JavaScript match differently in {_short(corpus[int(index)])}: "
                f"Python {py_matches.get(index, [])}, JavaScript {js_result['matches'].get(index, [])}"
            )
    return errors


def validate_document(document: Any, schema: dict[str, Any]) -> list[str]:
    """Return stable, path-qualified validation errors for one rules document."""
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema)
    schema_errors = sorted(
        validator.iter_errors(document),
        key=lambda error: tuple(str(part) for part in error.absolute_path),
    )
    errors = [
        f"{format_path(error.absolute_path)}: {error.message}"
        for error in schema_errors
    ]

    if not isinstance(document, dict):
        return errors

    return errors + pattern_errors(document)


def main() -> int:
    # Error messages quote patterns and texts in any script; a Windows console may not encode them.
    sys.stderr.reconfigure(errors="backslashreplace")
    try:
        document = load_json(RULES_PATH)
        schema = load_json(SCHEMA_PATH)
        errors = validate_document(document, schema)
    except (json.JSONDecodeError, OSError) as error:
        print(f"rules validation failed: {error}", file=sys.stderr)
        return 1

    if errors:
        print("rules validation failed:", file=sys.stderr)
        for error in errors:
            print(f"- {error}", file=sys.stderr)
        return 1

    print(f"validated {RULES_PATH.relative_to(ROOT)} against {SCHEMA_PATH.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
