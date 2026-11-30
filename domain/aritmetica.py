"""Módulo de aritmética inteira determinística para paridade Python/Dart."""

from __future__ import annotations


def div_arred(n: int, d: int) -> int:
    """Divide ``n`` por ``d`` com arredondamento half-up determinístico.

    Usa aritmética inteira pura: ``(2 * n + d) // (2 * d)`` com ``d > 0``.
    Rejeita ``float`` e ``bool`` estritamente (``type(x) is int``).

    Nota de paridade Dart:
        O Python usa divisão floor (``//``, arredonda em direção a ``-inf``).
        No Dart, o operador ``~/`` faz divisão truncada (em direção a zero),
        o que diverge para numeradores negativos (ex.: empate negativo).
        A implementação Dart equivalente deve usar divisão floor, ex.::

            int divArred(int n, int d) {
              if (d <= 0) throw ArgumentError.value(d, 'd', 'deve ser > 0');
              final num = 2 * n + d;
              final den = 2 * d;
              var q = num ~/ den;
              if (num < 0 && num % den != 0) q -= 1;
              return q;
            }
    """
    if type(n) is not int:
        raise TypeError(f"n deve ser int (recebido {type(n).__name__})")
    if type(d) is not int:
        raise TypeError(f"d deve ser int (recebido {type(d).__name__})")
    if d <= 0:
        raise ValueError(f"d deve ser > 0 (recebido {d})")
    return (2 * n + d) // (2 * d)
