"""Tests for the rules schema and regular-expression validation."""

from __future__ import annotations

import copy
import unittest

from scripts.validate_rules import RULES_PATH, SCHEMA_PATH, load_json, validate_document


class ValidateRulesTest(unittest.TestCase):
    def test_long_unterminated_character_class(self):
        if __package__:
            from .validate_rules import _has_non_ascii_boundary
        else:
            from validate_rules import _has_non_ascii_boundary

        pattern = "[" * 10_000 + r"\bé"
        self.assertFalse(_has_non_ascii_boundary(pattern))

    @classmethod
    def setUpClass(cls) -> None:
        cls.rules = load_json(RULES_PATH)
        cls.schema = load_json(SCHEMA_PATH)

    def test_current_rules_are_valid(self) -> None:
        self.assertEqual(validate_document(self.rules, self.schema), [])

    def test_missing_explanation_has_a_clear_path(self) -> None:
        rules = copy.deepcopy(self.rules)
        del rules["rules"][0]["explanation"]

        errors = validate_document(rules, self.schema)

        self.assertIn(
            "$.rules[0]: 'explanation' is a required property",
            errors,
        )

    def test_invalid_regular_expression_has_a_clear_path(self) -> None:
        rules = copy.deepcopy(self.rules)
        rules["exceptions"][0]["pattern"] = "(unclosed"

        errors = validate_document(rules, self.schema)

        self.assertTrue(
            any(
                error.startswith(
                    "$.exceptions[0].pattern: invalid regular expression:"
                )
                for error in errors
            ),
            errors,
        )

    def test_invalid_rewrite_regular_expression_has_a_clear_path(self) -> None:
        rules = copy.deepcopy(self.rules)
        rules["rewrites"][0]["pattern"] = "(unclosed"

        errors = validate_document(rules, self.schema)

        self.assertTrue(
            any(
                error.startswith(
                    "$.rewrites[0].pattern: invalid regular expression:"
                )
                for error in errors
            ),
            errors,
        )

    def assert_pattern_error(self, rules, path: str, text: str) -> None:
        errors = validate_document(rules, self.schema)
        self.assertTrue(
            any(error.startswith(path) and text in error for error in errors),
            errors,
        )

    def test_non_ascii_word_boundaries_are_rejected(self) -> None:
        for pattern in (r"\bсвинина\b", r"\bसूअर", r"豚\b"):
            with self.subTest(pattern=pattern):
                rules = copy.deepcopy(self.rules)
                rules["rules"][0]["pattern"] = pattern
                self.assert_pattern_error(rules, "$.rules[0].pattern:", "pork-ar")

    def test_ascii_boundaries_and_plain_arabic_are_valid(self) -> None:
        rules = copy.deepcopy(self.rules)
        rules["rules"][0]["pattern"] = r"\bporc\b"
        rules["rules"][1]["pattern"] = "خنزير"
        self.assertEqual(validate_document(rules, self.schema), [])

    def test_python_only_syntax_is_rejected(self) -> None:
        # Each of these compiles in Python (3.11 and later for possessive and atomic groups) but breaks
        # js/engine.js at load time, or means something else in JavaScript (\Z, \A and {,1} are text there).
        for pattern in (
            "(?i)pork gelatin", "po++rk", "(?>pork)", "(?P<x>pork)", "po(?#c)rk",
            "por{,1}k", r"\Apork", r"zero pork\Z",
        ):
            with self.subTest(pattern=pattern):
                rules = copy.deepcopy(self.rules)
                rules["rules"][0]["pattern"] = pattern
                self.assert_pattern_error(rules, "$.rules[0].pattern:", "")

    def test_python_only_exception_is_rejected(self) -> None:
        rules = copy.deepcopy(self.rules)
        rules["exceptions"].append({"id": "zero-pork", "pattern": r"zero pork\Z", "why": "test"})
        self.assert_pattern_error(
            rules, f"$.exceptions[{len(rules['exceptions']) - 1}].pattern:", "not portable to JavaScript"
        )

    def test_empty_match_is_rejected(self) -> None:
        rules = copy.deepcopy(self.rules)
        rules["rules"][2]["pattern"] = "(?:pork)?"
        self.assert_pattern_error(rules, "$.rules[2].pattern:", "matches an empty string")

    def test_python_and_javascript_must_match_the_same_text(self) -> None:
        # Python's $ also matches before a final line break, JavaScript's does not.
        rules = copy.deepcopy(self.rules)
        rules["rules"][0]["pattern"] = "salt$"
        self.assert_pattern_error(rules, "$.rules[0].pattern:", "match differently")

    def test_replace_allows_only_one_placeholder(self) -> None:
        index = next(i for i, w in enumerate(self.rules["rewrites"]) if "{0}" in w.get("replace", ""))
        for replace in (" arome_viande_{0} {1} ", " {} ", " {0} {0} ", " {{0}} "):
            with self.subTest(replace=replace):
                rules = copy.deepcopy(self.rules)
                rules["rewrites"][index]["replace"] = replace
                self.assert_pattern_error(rules, f"$.rewrites[{index}].replace:", "placeholder")

    def test_keep_and_group_must_exist(self) -> None:
        index = next(i for i, w in enumerate(self.rules["rewrites"]) if "keep" in w)
        rules = copy.deepcopy(self.rules)
        rules["rewrites"][index]["keep"] = 99
        self.assert_pattern_error(rules, f"$.rewrites[{index}].keep:", "does not exist")

        rules = copy.deepcopy(self.rules)
        rules["flavourings"][0]["group"] = 99
        self.assert_pattern_error(rules, "$.flavourings[0].group:", "does not exist")


if __name__ == "__main__":
    unittest.main()
