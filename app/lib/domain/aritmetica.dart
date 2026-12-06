/// Módulo de aritmética inteira determinística para paridade Python/Dart.
library;

/// Divide [n] por [d] com arredondamento half-up determinístico.
///
/// Usa aritmética inteira pura: divisão floor de `(2 * n + d) / (2 * d)`
/// com [d] > 0, replicando exatamente `div_arred` de `domain/aritmetica.py`.
int divArred(int n, int d) {
  if (d <= 0) {
    throw ArgumentError.value(d, 'd', 'deve ser > 0');
  }
  final num = 2 * n + d;
  final den = 2 * d;
  var q = num ~/ den;
  if (num < 0 && num % den != 0) {
    q -= 1;
  }
  return q;
}
