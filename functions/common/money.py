"""Formatação determinística de centavos (int) para BRL sem usar float."""

from __future__ import annotations


def formatar_centavos_brl(centavos: int) -> str:
    """Formata um valor inteiro em centavos para moeda BRL (ex.: ``R$ 6.450,00``)."""
    if type(centavos) is not int:
        raise TypeError(f"centavos deve ser int (recebido {type(centavos).__name__})")

    negativo = centavos < 0
    reais, resto = divmod(abs(centavos), 100)
    reais_str = f"{reais:,}".replace(",", ".")
    prefixo = "-R$" if negativo else "R$"
    return f"{prefixo} {reais_str},{resto:02d}"
