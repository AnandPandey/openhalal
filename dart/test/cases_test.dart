import 'dart:convert';
import 'dart:io';

import 'package:openhalal/openhalal.dart';
import 'package:test/test.dart';

void main() {
  final casesFile = _findRepoFile('tests/cases.json');
  final rulesFile = _findRepoFile('data/rules.json');
  OpenHalal.use(OpenHalal.fromJson(rulesFile.readAsStringSync()));

  final cases = (jsonDecode(casesFile.readAsStringSync()) as List<dynamic>)
      .cast<Map<String, dynamic>>();

  test('shared conformance suite is complete', () {
    expect(cases, isNotEmpty);
  });

  for (final c in cases) {
    test(c['name'] as String, () {
      final result = check(
        (c['ingredients'] as String?) ?? '',
        labels: _stringList(c['labels']),
        additives: _stringList(c['additives']),
        tags: _stringList(c['tags']),
      );
      expect(result.verdict, c['expect'], reason: jsonEncode(result.toJson()));
      if (c.containsKey('reasons')) {
        expect(result.reasons.length, c['reasons'],
            reason: jsonEncode(result.toJson()));
      }
      if (c.containsKey('found')) {
        final got = [for (final r in result.reasons) r.found]..sort();
        final want = [..._stringList(c['found'])]..sort();
        expect(got, want, reason: jsonEncode(result.toJson()));
      }
      if (c.containsKey('rules')) {
        final got = [for (final r in result.reasons) r.rule]..sort();
        final want = [..._stringList(c['rules'])]..sort();
        expect(got, want, reason: jsonEncode(result.toJson()));
      }
    });
  }
}

List<String> _stringList(Object? value) {
  if (value == null) return const [];
  return [for (final item in value as List<dynamic>) item.toString()];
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
