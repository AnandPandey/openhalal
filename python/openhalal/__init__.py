"""openhalal: explainable halal screening of food ingredient lists.

    >>> from openhalal import check
    >>> r = check("sugar, pork gelatin")
    >>> r.verdict
    'haram'
    >>> r.reasons[0].found
    'pork gelatin'

The rules live in rules.json, shared with the JavaScript and Dart packages.
A product is only ever called halal when it carries a halal certification label.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

__all__ = ["check", "normalize", "Reason", "Result", "RULES", "VERDICTS"]
__version__ = "0.3.2"

VERDICTS = ("halal_certified", "no_forbidden", "doubtful", "haram", "unknown")


def _load() -> dict:
    here = Path(__file__).resolve().parent
    for p in (here / "rules.json", here.parent.parent / "data" / "rules.json"):
        if p.is_file():
            return json.loads(p.read_text(encoding="utf-8"))
    raise FileNotFoundError("rules.json not found")


RULES = _load()
_ACCENTS = RULES["accents"]
# re.ASCII gives \b, \w and \d the same meaning as in JavaScript (no "u" flag), so both engines
# agree next to CJK, Arabic or superscript characters. normalize() maps Unicode spaces to " ".
# The text is already lower-case and patterns are written in lower case, so no IGNORECASE: it
# would only switch off the fast first-character checks of the regex engine.
_FLAGS = re.ASCII
_RULES = [(r["id"], r["level"], re.compile(r["pattern"], _FLAGS), r["explanation"]) for r in RULES["rules"]]
_EXCEPTIONS = [re.compile(e["pattern"], _FLAGS) for e in RULES["exceptions"]]
_REWRITES = [(re.compile(w["pattern"], _FLAGS), w.get("keep"), w.get("replace")) for w in RULES.get("rewrites", [])]
_FLAVOURS = [(re.compile(f["pattern"], re.ASCII), f["group"]) for f in RULES["flavourings"]]
# Invisible characters (soft hyphen, zero-width space/joiners, word joiner, BOM) can sit inside a word
# ("r\u200bum") or between two words ("no\ufeffpork"), and a word can be split by a hyphen at a line
# break ("Kochschin-\nken"). Such a list is read twice, once with the word joined and once as printed,
# and every reason found in either reading is kept.
_INVISIBLE = re.compile(r"[\u00ad\u200b\u200c\u200d\u2060\ufeff]")
_LINE_HYPHEN = re.compile(r"(?<=[a-z])-[ \t]*\r?\n[ \t]*(?=[a-z])")
_MARKERS = [(re.compile(r"^arome_(?:alcool|viande)_(\w+)$"), r"\1 flavouring"), (re.compile(r"^levure_biere$"), "brewer's yeast"),
            (re.compile(r"^(root|birch|ginger)_beer$"), r"\1 beer"), (re.compile(r"^(malz|ingwer|gember)_bier$"), r"\1bier")]
_LABELS = set(RULES["halal_labels"])
_GELATIN_WORD = re.compile("gelatin|j[ae]latii?n|جيلاتين|젤라틴")


@dataclass(frozen=True)
class Reason:
    level: str  # "haram" or "doubtful"
    found: str  # the words found in the list
    rule: str  # rule id in rules.json
    explanation: dict  # {"en": ..., "fr": ...}

    def text(self, lang: str = "en") -> str:
        return self.explanation.get(lang) or self.explanation["en"]


@dataclass(frozen=True)
class Result:
    verdict: str
    reasons: list = field(default_factory=list)
    certified: bool = False

    @property
    def found(self) -> list:
        return list(dict.fromkeys(r.found for r in self.reasons))

    def to_dict(self, lang: str = "en") -> dict:
        return {
            "verdict": self.verdict,
            "certified": self.certified,
            "reasons": [{"level": r.level, "found": r.found, "rule": r.rule, "explanation": r.text(lang)} for r in self.reasons],
        }


def normalize(text: str) -> str:
    """Lower-case and strip accents (French, German, Turkish, Spanish...)."""
    text = text.replace("İ", "i").lower()
    return "".join(_ACCENTS.get(c, c) for c in text)


def _flavour(m: re.Match, group) -> str:
    groups = group if isinstance(group, list) else [group]
    word = next((m.group(g) for g in groups if m.group(g)), "")
    return f"arome_alcool_{word}"


def _search(ingredients: str, additives: list[str]) -> list[Reason]:
    text = normalize(ingredients)
    joined = _LINE_HYPHEN.sub("", _INVISIBLE.sub("", text))
    if joined == text:
        return _tidy(_scan(text, additives))
    reasons = _scan(joined, additives)
    for r in _scan(_INVISIBLE.sub("|", text), additives):
        if not any(o.level == r.level and o.found == r.found for o in reasons):
            reasons.append(r)
    return _tidy(reasons)


def _scan(text: str, additives: list[str]) -> list[Reason]:
    for ex in _EXCEPTIONS:
        text = ex.sub(" ", text)
    for rx, keep, replace in _REWRITES:
        if keep:
            text = rx.sub(lambda m, k=keep: f" {m.group(k) or ''} ", text)
        else:
            text = rx.sub(lambda m, r=replace: r.format(next((g for g in m.groups() if g), "")), text)
    for pattern, group in _FLAVOURS:
        text = pattern.sub(lambda m, g=group: _flavour(m, g), text)
    codes = " ".join(a.replace("en:", "").replace("fr:", "") for a in additives)
    target = f"{text} {normalize(codes)}"

    reasons: list[Reason] = []
    seen = set()
    for rid, level, rx, expl in _RULES:
        for m in rx.finditer(target):
            word = m.group(0).strip()
            for mk, shown in _MARKERS:
                word = mk.sub(shown, word)
            if (level, word) not in seen:
                seen.add((level, word))
                reasons.append(Reason(level, word, rid, expl))
    return reasons


def _tidy(reasons: list[Reason]) -> list[Reason]:
    # "pork gelatin" found as haram: drop the plain "gelatin" doubt.
    if any(r.level == "haram" and _GELATIN_WORD.search(r.found) for r in reasons):
        reasons = [r for r in reasons if not (r.level == "doubtful" and r.rule == "gelatin")]
    # "porc" inside "gelatine de porc": keep only the most precise mention.
    return [r for r in reasons
            if not any(o is not r and o.level == r.level and len(o.found) > len(r.found) and r.found in o.found for o in reasons)]


def check(ingredients: str = "", labels=(), additives=(), tags=()) -> Result:
    """Screen one product.

    ingredients: the ingredient list as printed (any supported language).
    labels: Open Food Facts label tags, e.g. ["en:halal"].
    additives: additive tags, e.g. ["en:e471"].
    tags: Open Food Facts normalized ingredient tags, e.g. ["en:pork-gelatin"].
    """
    reasons = _search(ingredients or "", list(additives))
    if tags:
        t = ", ".join(x.split(":", 1)[-1].replace("-", " ") for x in tags)
        for r in _search(t, []):
            if not any(y.rule == r.rule for y in reasons):
                reasons.append(r)
    certified = any(l.lower() in _LABELS for l in labels)
    empty = not (ingredients or "").strip() and not additives and not tags

    haram = [r for r in reasons if r.level == "haram"]
    doubtful = [r for r in reasons if r.level == "doubtful"]
    if haram:
        return Result("haram", haram + doubtful, certified)
    if certified:
        return Result("halal_certified", doubtful, True)
    if empty:
        return Result("unknown", [], False)
    if doubtful:
        return Result("doubtful", doubtful, False)
    return Result("no_forbidden", [], False)
