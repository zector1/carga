"""Resumo financeiro e de estoque de uma viagem."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from domain.entidades import CONFIRMADO, Compra, Gasto, Perda, Venda
from domain.estoque import calcular_estoque


@dataclass(frozen=True)
class ResumoViagem:
    """Totais financeiros (em centavos) e estoque derivado da viagem."""

    total_compras_centavos: int
    total_vendas_centavos: int
    total_gastos_centavos: int
    lucro_centavos: int
    estoque: int


def _elegivel(status: str, item_viagem_id: str, viagem_id: str | None) -> bool:
    if status != CONFIRMADO:
        return False
    if viagem_id is not None and item_viagem_id != viagem_id:
        return False
    return True


def resumir_viagem(
    compras: Iterable[Compra],
    vendas: Iterable[Venda],
    gastos: Iterable[Gasto],
    perdas: Iterable[Perda],
    viagem_id: str | None = None,
) -> ResumoViagem:
    """Calcula os totais confirmados e o estoque derivado de uma viagem."""
    compras_lista = list(compras)
    vendas_lista = list(vendas)
    perdas_lista = list(perdas)

    total_compras = sum(
        c.quantidade * c.preco_unit_centavos
        for c in compras_lista
        if _elegivel(c.status, c.viagem_id, viagem_id)
    )
    total_vendas = sum(
        v.quantidade * v.preco_unit_centavos
        for v in vendas_lista
        if _elegivel(v.status, v.viagem_id, viagem_id)
    )
    total_gastos = sum(
        g.valor_centavos
        for g in gastos
        if _elegivel(g.status, g.viagem_id, viagem_id)
    )
    lucro = total_vendas - total_compras - total_gastos
    estoque = calcular_estoque(
        compras_lista, vendas_lista, perdas_lista, viagem_id=viagem_id
    )

    return ResumoViagem(
        total_compras_centavos=total_compras,
        total_vendas_centavos=total_vendas,
        total_gastos_centavos=total_gastos,
        lucro_centavos=lucro,
        estoque=estoque,
    )
