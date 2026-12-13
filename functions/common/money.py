"""Formatação e parsing determinístico de centavos (int) para BRL sem usar float."""

from __future__ import annotations

import re

_BRL_TOKEN_RE = re.compile(
    r"(?<!\d)(\d{1,3}(?:\.\d{3})+(?:,\d{1,2})?|\d+(?:[.,]\d{1,2})?)(?!\d)"
)


def formatar_centavos_brl(centavos: int) -> str:
    """Formata um valor inteiro em centavos para moeda BRL (ex.: ``R$ 6.450,00``)."""
    if type(centavos) is not int:
        raise TypeError(f"centavos deve ser int (recebido {type(centavos).__name__})")

    negativo = centavos < 0
    reais, resto = divmod(abs(centavos), 100)
    reais_str = f"{reais:,}".replace(",", ".")
    prefixo = "-R$" if negativo else "R$"
    return f"{prefixo} {reais_str},{resto:02d}"


def parse_brl_para_centavos(texto: str) -> int | None:
    """Converte um valor monetário em texto (ex.: ``'3,50'``, ``'R$ 1.050,00'``, ``'2'``) para centavos inteiros."""
    s = texto.strip()
    if not s:
        return None
    matches = _BRL_TOKEN_RE.findall(s)
    if len(matches) != 1:
        return None
    token = matches[0]
    if "," in token:
        inteira_str, dec_str = token.replace(".", "").split(",", 1)
    elif "." in token:
        partes = token.split(".")
        if len(partes) == 2 and len(partes[1]) <= 2:
            inteira_str, dec_str = partes[0], partes[1]
        else:
            inteira_str, dec_str = token.replace(".", ""), ""
    else:
        inteira_str, dec_str = token, ""

    inteira = int(inteira_str) if inteira_str else 0
    dec = int(dec_str.ljust(2, "0")) if dec_str else 0
    return inteira * 100 + dec
