import 'dart:convert';
import 'dart:io';

import 'package:openhalal/openhalal.dart';
import 'package:test/test.dart';

void main() {
  late final String rulesJson;
  late final Map<String, dynamic> rulesMap;
  late final OpenHalal engine;

  setUpAll(() {
    rulesJson = _findRepoFile('data/rules.json').readAsStringSync();
    rulesMap = jsonDecode(rulesJson) as Map<String, dynamic>;
    engine = OpenHalal.fromJson(rulesJson);
    OpenHalal.use(engine);
  });

  test('fromJson and fromMap agree with the default checker', () {
    final fromMap = OpenHalal.fromMap(rulesMap);
    const sample = 'sucre, gélatine de porc, arôme naturel de rhum';
    expect(fromMap.check(sample).verdict, engine.check(sample).verdict);
    expect(
      [for (final r in fromMap.check(sample).reasons) r.found],
      [for (final r in engine.check(sample).reasons) r.found],
    );
  });

  test('pork gelatin is haram and names the words found', () {
    final r = check('sugar, pork gelatin');
    expect(r.verdict, 'haram');
    expect(r.reasons, isNotEmpty);
    expect(r.reasons.first.found, 'pork gelatin');
    expect(r.reasons.first.rule, 'pork-gelatin');
    expect(r.reasons.first.text('fr'), isNotEmpty);
    expect(r.found, contains('pork gelatin'));
  });

  test('wine vinegar is not treated as wine', () {
    expect(check('water, red wine vinegar, sugar').verdict, 'no_forbidden');
  });

  test('halal certification is reported only with a label', () {
    final r = check('chicken breast, salt', labels: ['en:halal']);
    expect(r.verdict, 'halal_certified');
    expect(r.certified, isTrue);
  });

  test('empty ingredient list is unknown', () {
    expect(check('').verdict, 'unknown');
    expect(check('   ').verdict, 'unknown');
    expect(check('\uFEFF').verdict, 'unknown');
  });

  test('normalize strips accents and lower-cases', () {
    expect(normalize('Gélatine'), 'gelatine');
    expect(normalize('DOMUZ YAĞI'), 'domuz yagi');
    expect(normalize('_vin_ rouge'), ' vin  rouge');
  });

  test('HTML entities and NFKC compatibility forms are folded', () {
    expect(normalize('g&eacute;latine'), 'gelatine');
    expect(normalize('ﾜｲﾝ'), 'ワイン');
  });

  test('every rules.json pattern compiles with unicode: true', () {
    var count = 0;
    for (final key in ['rules', 'exceptions', 'rewrites', 'flavourings']) {
      for (final entry in rulesMap[key]! as List<dynamic>) {
        final pattern = (entry as Map)['pattern'] as String;
        expect(() => RegExp(pattern, unicode: true), returnsNormally,
            reason: pattern);
        count++;
      }
    }
    expect(count, greaterThan(100));
  });

  test('Reason.text falls back to English', () {
    final r = check('pork');
    expect(r.reasons.first.text('en'), r.reasons.first.explanation['en']);
    expect(r.reasons.first.text('zz'), r.reasons.first.explanation['en']);
  });

  test('verdicts list matches the documented five outcomes', () {
    expect(verdicts, [
      'halal_certified',
      'no_forbidden',
      'doubtful',
      'haram',
      'unknown',
    ]);
  });

  test('additives and tags are screened', () {
    expect(check('', additives: ['en:e471']).verdict, 'doubtful');
    expect(check('sugar', tags: ['en:pork-gelatin']).verdict, 'haram');
  });
}

File _findRepoFile(String relative) {
  var dir = Directory.current.absolute;
  for (var i = 0; i < 8; i++) {
    final file = File('${dir.path}/$relative');
    if (file.existsSync()) return file;
    final parent = dir.parent;
    if (parent.path == dir.path) break;
    dir = parent;
  }
  throw StateError('$relative not found from ${Directory.current.path}');
}
