/// Flutter web and other platforms without `dart:io`.
Map<String, dynamic> loadDefaultRulesMap() {
  throw UnsupportedError(
    'This platform cannot read rules.json from disk. '
    'Load the shared rules with OpenHalal.fromJson(...) or '
    'OpenHalal.useRulesJson(...), for example from a Flutter asset.',
  );
}
