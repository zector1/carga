"""Cálculo derivado de estoque em código puro."""

from __future__ import annotations

from collections.abc import Iterable

from domain.entidades import CONFIRMADO, Compra, Perda, Venda


def _elegivel(status: str, item_viagem_id: str, viagem_id: str | None) -> bool:
    if status != CONFIRMADO:
        return False
    if viagem_id is not None and item_viagem_id != viagem_id:
        return False
    return True


def calcular_estoque(
    compras: Iterable[Compra],
    vendas: Iterable[Venda],
    perdas: Iterable[Perda],
    viagem_id: str | None = None,
) -> int:
    """Deriva o saldo de estoque: compras - vendas - perdas confirmadas."""
    total_compras = sum(
        c.quantidade for c in compras if _elegivel(c.status, c.viagem_id, viagem_id)
    )
    total_vendas = sum(
        v.quantidade for v in vendas if _elegivel(v.status, v.viagem_id, viagem_id)
    )
    total_perdas = sum(
        p.quantidade for p in perdas if _elegivel(p.status, p.viagem_id, viagem_id)
    )
    return total_compras - total_vendas - total_perdas
