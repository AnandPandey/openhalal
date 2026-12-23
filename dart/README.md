# OpenHalal for Dart and Flutter

Explainable halal screening of food ingredient lists, in 15+ languages.
This package reads the same [`data/rules.json`](../data/rules.json) as the
Python and JavaScript engines and is checked against the same
[`tests/cases.json`](../tests/cases.json).

A product is only ever called halal when it carries a halal certification label.

## Install

The package is not on pub.dev yet. Until then, add it from GitHub:

```yaml
dependencies:
  openhalal:
    git:
      url: https://github.com/sTUNTOW/openhalal.git
      path: dart
```

Copy [`data/rules.json`](../data/rules.json) into your app assets (`python scripts/sync.py`
also writes a copy to `dart/rules.json`).

## Dart

On the Dart VM the engine looks for `rules.json` on disk (`data/rules.json` in
this repository, or a copy next to the package):

```dart
import 'package:openhalal/openhalal.dart';

void main() {
  final r = check('sucre, gélatine de porc, arôme naturel de rhum');
  print(r.verdict); // haram
  print([for (final reason in r.reasons) reason.found]);
  print(r.reasons.first.text('fr'));
}
```

You can also pass the rules yourself, with no `dart:io` involved:

```dart
import 'dart:convert';
import 'dart:io';
import 'package:openhalal/openhalal.dart';

void main() {
  final rules = jsonDecode(File('rules.json').readAsStringSync())
      as Map<String, dynamic>;
  final engine = OpenHalal.fromMap(rules);
  print(engine.check('water, red wine vinegar, sugar').verdict); // no_forbidden
  print(engine.check('chicken breast, salt', labels: ['en:halal']).verdict);
}
```

## Flutter

Load the bundled asset, then use either the instance API or the top-level
helpers:

```dart
import 'package:flutter/services.dart';
import 'package:openhalal/openhalal.dart';

Future<Result> screen(String ingredients, {List<String> labels = const []}) async {
  final json = await rootBundle.loadString('assets/rules.json');
  OpenHalal.useRulesJson(json);
  return check(ingredients, labels: labels);
}
```

`OpenHalal.fromJson` / `OpenHalal.fromMap` never import `dart:io`, so the same
code runs on Flutter mobile, desktop and web.

## API

| Call | Meaning |
|---|---|
| `check(ingredients, {labels, additives, tags})` | Screen one product with the default rules. |
| `normalize(text)` | Lower-case and strip accents, as the rules expect. |
| `OpenHalal.fromJson(String)` | Compile rules from a JSON string. |
| `OpenHalal.fromMap(Map)` | Compile rules from a decoded map. |
| `OpenHalal.useRulesJson(String)` | Install those rules as the default checker. |
| `result.verdict` | `haram`, `doubtful`, `no_forbidden`, `halal_certified` or `unknown`. |
| `result.reasons` | Each finding: `level`, `found`, `rule`, `text([lang])`. |

Pass Open Food Facts tags when you have them:

```dart
check(
  product.ingredientsText,
  labels: product.labelsTags,
  additives: product.additivesTags,
  tags: product.ingredientsTags,
);
```

## Tests

From the repository root:

```bash
python scripts/sync.py          # optional: copies data/rules.json into dart/
cd dart
dart pub get
dart analyze
dart test
```

`dart test` runs every case in `tests/cases.json`.

## Licence

MIT. Product data fetched from Open Food Facts is under the ODbL.
