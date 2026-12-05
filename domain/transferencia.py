"""Cálculo puro de transferência de sobra de estoque entre viagens."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from rapidfuzz import fuzz

from domain.entidades import Compra, Perda, Venda
from domain.matching import normalizar_nome
from domain.viagem import calcular_metricas_viagem


@dataclass(frozen=True)
class ResultadoTransferencia:
    """Resultado determinístico (inteiros puros) da transferência de sobra."""

    qtd_sobra: int
    custo_medio_unit_centavos: int
    custo_sobra_centavos: int
    produtos_compativeis: bool


def produtos_sao_compativeis(
    produto_origem: str | None,
    produto_destino: str | None,
) -> bool:
    """Verifica se os produtos de origem e destino são compatíveis (WRatio >= 85).

    Retorna ``True`` se algum dos nomes for ``None`` ou vazio após normalização.
    """
    if produto_origem is None or produto_destino is None:
        return True

    norm_orig = normalizar_nome(produto_origem)
    norm_dest = normalizar_nome(produto_destino)
    if not norm_orig or not norm_dest:
        return True

    return int(fuzz.WRatio(norm_orig, norm_dest) + 0.5) >= 85


def calcular_transferencia_sobra(
    compras: Iterable[Compra],
    vendas: Iterable[Venda],
    perdas: Iterable[Perda],
    viagem_id: str | None = None,
    produto_origem: str | None = None,
    produto_destino: str | None = None,
) -> ResultadoTransferencia:
    """Calcula a sobra transferível, custo médio unitário e custo total da sobra."""
    metricas = calcular_metricas_viagem(
        compras=compras,
        vendas=vendas,
        gastos=(),
        perdas=perdas,
        viagem_id=viagem_id,
    )

    qtd_sobra = max(0, metricas.resumo.estoque)
    custo_medio = metricas.custo_medio_unit_centavos
    custo_sobra = qtd_sobra * custo_medio
    compativeis = produtos_sao_compativeis(produto_origem, produto_destino)

    return ResultadoTransferencia(
        qtd_sobra=qtd_sobra,
        custo_medio_unit_centavos=custo_medio,
        custo_sobra_centavos=custo_sobra,
        produtos_compativeis=compativeis,
    )
