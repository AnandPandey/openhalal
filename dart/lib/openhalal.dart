/// OpenHalal: explainable halal screening of food ingredient lists.
///
/// The rules live in `rules.json`, shared with the Python and JavaScript
/// packages. A product is only ever called halal when it carries a halal
/// certification label.
///
/// ```dart
/// import 'package:openhalal/openhalal.dart';
///
/// final r = check('sugar, pork gelatin');
/// print(r.verdict); // haram
/// ```
library;

export 'src/engine.dart' show OpenHalal, verdicts;
export 'src/models.dart' show Reason, Result;

import 'src/engine.dart';
import 'src/models.dart';

/// Screen one product with the shared default rules.
///
/// On the Dart VM the default rules are read from `rules.json`. Flutter apps
/// should load the asset first:
///
/// ```dart
/// OpenHalal.useRulesJson(await rootBundle.loadString('assets/rules.json'));
/// ```
Result check(
  String ingredients, {
  List<String> labels = const [],
  List<String> additives = const [],
  List<String> tags = const [],
}) =>
    OpenHalal.instance.check(
      ingredients,
      labels: labels,
      additives: additives,
      tags: tags,
    );

/// Lower-case and strip accents using the shared default rules.
String normalize(String text) => OpenHalal.instance.normalize(text);

/// The parsed default `rules.json`.
Map<String, dynamic> get rules => OpenHalal.instance.rules;
