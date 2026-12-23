/// One finding in an ingredient list.
class Reason {
  /// Creates a reason.
  const Reason({
    required this.level,
    required this.found,
    required this.rule,
    required this.explanation,
  });

  /// `haram` or `doubtful`.
  final String level;

  /// The words found in the ingredient list.
  final String found;

  /// Rule id in `rules.json`.
  final String rule;

  /// Localised explanations keyed by language code (`en`, `fr`, …).
  final Map<String, String> explanation;

  /// Explanation in [lang], falling back to English.
  String text([String lang = 'en']) =>
      explanation[lang] ?? explanation['en'] ?? '';

  /// JSON-friendly map. [lang] selects the explanation text.
  Map<String, Object?> toJson([String lang = 'en']) => {
        'level': level,
        'found': found,
        'rule': rule,
        'explanation': text(lang),
      };

  @override
  String toString() => 'Reason($level, $found, $rule)';
}

/// Outcome of [OpenHalal.check] / [check].
class Result {
  /// Creates a result.
  const Result({
    required this.verdict,
    required this.certified,
    required this.reasons,
  });

  /// One of [verdicts].
  final String verdict;

  /// Whether a recognised halal certification label was present.
  final bool certified;

  /// Findings, haram first, then doubtful.
  final List<Reason> reasons;

  /// Unique `found` strings, in first-seen order.
  List<String> get found {
    final seen = <String>{};
    final out = <String>[];
    for (final reason in reasons) {
      if (seen.add(reason.found)) out.add(reason.found);
    }
    return out;
  }

  /// JSON-friendly map.
  Map<String, Object?> toJson([String lang = 'en']) => {
        'verdict': verdict,
        'certified': certified,
        'reasons': [for (final reason in reasons) reason.toJson(lang)],
      };

  @override
  String toString() =>
      'Result($verdict, certified: $certified, reasons: $reasons)';
}
