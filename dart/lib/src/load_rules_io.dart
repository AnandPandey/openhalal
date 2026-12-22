import 'dart:convert';
import 'dart:io';

/// Loads `rules.json` from the package directory, the repository `data/`
/// folder, or the current working directory. Used by the Dart CLI and tests.
Map<String, dynamic> loadDefaultRulesMap() {
  final file = _findRulesFile();
  if (file == null) {
    throw StateError(
      'rules.json not found. Run from the OpenHalal repository, copy '
      'data/rules.json next to the package, or call OpenHalal.fromJson(...).',
    );
  }
  final decoded = jsonDecode(file.readAsStringSync());
  if (decoded is! Map<String, dynamic>) {
    throw const FormatException('rules.json must be a JSON object');
  }
  return decoded;
}

File? _findRulesFile() {
  final starts = <Directory>[Directory.current];
  try {
    if (Platform.script.scheme == 'file') {
      starts.add(File(Platform.script.toFilePath()).parent);
    }
  } on UnsupportedError {
    // Some embedders expose a non-file script URI.
  }

  const names = ['rules.json', 'data/rules.json', 'dart/rules.json'];
  for (final start in starts) {
    var dir = start.absolute;
    for (var i = 0; i < 8; i++) {
      for (final name in names) {
        final file = File('${dir.path}${Platform.pathSeparator}$name');
        if (file.existsSync()) return file;
      }
      final parent = dir.parent;
      if (parent.path == dir.path) break;
      dir = parent;
    }
  }
  return null;
}
