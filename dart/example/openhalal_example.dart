import 'package:openhalal/openhalal.dart';

void main() {
  final result = check('Zucker, Glukosesirup, Schweinegelatine, Rum-Aroma');
  print(result.verdict.toUpperCase());
  for (final reason in result.reasons) {
    print('  - [${reason.level}] ${reason.found}: ${reason.text()}');
  }
}
