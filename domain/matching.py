"""Normalização de nomes e matching aproximado de parceiros com rapidfuzz."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass

from rapidfuzz import fuzz

from domain.entidades import Parceiro

_RE_NAO_ALNUM = re.compile(r"[^a-z0-9\s]")
_RE_ESPACOS = re.compile(r"\s+")


@dataclass(frozen=True)
class ResultadoMatch:
    """Resultado do matching aproximado de um parceiro."""

    parceiro: Parceiro | None
    score: int
    candidatos: list[tuple[Parceiro, int]]
    ambiguo: bool


def normalizar_nome(texto: str) -> str:
    """Normaliza nome para minúsculas, sem acentos, sem pontuação e espaços colapsados."""
    decomposed = unicodedata.normalize("NFKD", texto)
    sem_acento = "".join(
        ch for ch in decomposed if unicodedata.category(ch) != "Mn"
    )
    minusculo = sem_acento.lower()
    sem_pontuacao = _RE_NAO_ALNUM.sub(" ", minusculo)
    return _RE_ESPACOS.sub(" ", sem_pontuacao).strip()


def _score_inteiro(nome_norm: str, alvo_norm: str) -> int:
    # Usa fuzz.WRatio (lida com reordenação de tokens, erros de digitação e
    # primeiro nome vs nome completo). O retorno float [0..100] do rapidfuzz é
    # convertido por half-up explícito para int sem usar round().
    bruto = fuzz.WRatio(nome_norm, alvo_norm)
    return int(bruto + 0.5)


def encontrar_parceiro(
    nome: str,
    parceiros: Iterable[Parceiro],
    tipo: str | None = None,
    limiar: int = 85,
) -> ResultadoMatch:
    """Encontra o parceiro mais próximo usando ``rapidfuzz.fuzz.WRatio``.

    Compara o nome normalizado contra ``nome_normalizado`` (ou ``nome``) e todos
    os ``apelidos`` do parceiro, pegando a maior pontuação por parceiro.
    Se os dois melhores candidatos atingirem ``>= limiar`` e diferirem por menos
    de 5 pontos, marca ``ambiguo=True`` e retorna ``parceiro=None``.
    """
    if type(limiar) is not int:
        raise TypeError(f"limiar deve ser int (recebido {type(limiar).__name__})")

    nome_norm = normalizar_nome(nome)
    if not nome_norm:
        return ResultadoMatch(parceiro=None, score=0, candidatos=[], ambiguo=False)

    avaliados: list[tuple[Parceiro, int]] = []
    for parceiro in parceiros:
        if tipo is not None and parceiro.tipo != tipo:
            continue

        alvos: list[str] = []
        for bruto in (parceiro.nome_normalizado, parceiro.nome, *parceiro.apelidos):
            norm = normalizar_nome(bruto)
            if norm and norm not in alvos:
                alvos.append(norm)

        if not alvos:
            continue

        melhor_score = max(_score_inteiro(nome_norm, alvo) for alvo in alvos)
        avaliados.append((parceiro, melhor_score))

    if not avaliados:
        return ResultadoMatch(parceiro=None, score=0, candidatos=[], ambiguo=False)

    avaliados.sort(key=lambda item: (-item[1], normalizar_nome(item[0].nome)))
    melhor_parceiro, melhor_score = avaliados[0]

    if melhor_score < limiar:
        return ResultadoMatch(
            parceiro=None,
            score=melhor_score,
            candidatos=avaliados,
            ambiguo=False,
        )

    if len(avaliados) >= 2:
        segundo_score = avaliados[1][1]
        if segundo_score >= limiar and (melhor_score - segundo_score) < 5:
            return ResultadoMatch(
                parceiro=None,
                score=melhor_score,
                candidatos=avaliados,
                ambiguo=True,
            )

    return ResultadoMatch(
        parceiro=melhor_parceiro,
        score=melhor_score,
        candidatos=avaliados,
        ambiguo=False,
    )
