"""Resumo financeiro e de estoque de uma viagem."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from domain.aritmetica import div_arred
from domain.entidades import (
    CONFIRMADO,
    ORIGEM_LANCAMENTO_NORMAL,
    ORIGEM_LANCAMENTO_TRANSFERENCIA,
    Compra,
    Gasto,
    Perda,
    Venda,
)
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
    total_transferencias_saida = sum(
        p.valor_centavos
        for p in perdas_lista
        if _elegivel(p.status, p.viagem_id, viagem_id)
        and p.origem == ORIGEM_LANCAMENTO_TRANSFERENCIA
    )
    lucro = total_vendas - total_compras - total_gastos + total_transferencias_saida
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


@dataclass(frozen=True)
class MetricasViagem:
    """Métricas operacionais e financeiras detalhadas de uma viagem (inteiros puros)."""

    resumo: ResumoViagem
    qtd_comprada: int
    qtd_vendida: int
    qtd_perdida: int
    total_recebido_vendas_centavos: int
    total_fiado_vendas_centavos: int
    custo_medio_unit_centavos: int
    valor_estoque_custo_centavos: int
    preco_empate_restante_centavos: int | None
    total_transferencias_saida_centavos: int = 0
    qtd_transferida: int = 0


def calcular_metricas_viagem(
    compras: Iterable[Compra],
    vendas: Iterable[Venda],
    gastos: Iterable[Gasto],
    perdas: Iterable[Perda],
    viagem_id: str | None = None,
) -> MetricasViagem:
    """Calcula métricas completas da viagem em aritmética inteira pura (zero float)."""
    compras_lista = list(compras)
    vendas_lista = list(vendas)
    gastos_lista = list(gastos)
    perdas_lista = list(perdas)

    resumo = resumir_viagem(
        compras_lista, vendas_lista, gastos_lista, perdas_lista, viagem_id=viagem_id
    )

    compras_ok = [c for c in compras_lista if _elegivel(c.status, c.viagem_id, viagem_id)]
    vendas_ok = [v for v in vendas_lista if _elegivel(v.status, v.viagem_id, viagem_id)]
    perdas_ok = [p for p in perdas_lista if _elegivel(p.status, p.viagem_id, viagem_id)]

    qtd_comprada = sum(c.quantidade for c in compras_ok)
    qtd_vendida = sum(v.quantidade for v in vendas_ok)
    qtd_perdida = sum(
        p.quantidade for p in perdas_ok if p.origem == ORIGEM_LANCAMENTO_NORMAL
    )
    qtd_transferida = sum(
        p.quantidade for p in perdas_ok if p.origem == ORIGEM_LANCAMENTO_TRANSFERENCIA
    )
    total_transferencias_saida = sum(
        p.valor_centavos
        for p in perdas_ok
        if p.origem == ORIGEM_LANCAMENTO_TRANSFERENCIA
    )

    total_recebido_vendas = sum(v.valor_pago_centavos for v in vendas_ok)
    total_fiado_vendas = sum(
        max(0, v.quantidade * v.preco_unit_centavos - v.valor_pago_centavos)
        for v in vendas_ok
    )

    custo_medio_unit = (
        div_arred(resumo.total_compras_centavos, qtd_comprada) if qtd_comprada > 0 else 0
    )
    valor_estoque_custo = resumo.estoque * custo_medio_unit if resumo.estoque > 0 else 0

    if resumo.estoque <= 0:
        preco_empate_restante: int | None = None
    elif resumo.lucro_centavos < 0:
        preco_empate_restante = div_arred(-resumo.lucro_centavos, resumo.estoque)
    else:
        preco_empate_restante = 0

    return MetricasViagem(
        resumo=resumo,
        qtd_comprada=qtd_comprada,
        qtd_vendida=qtd_vendida,
        qtd_perdida=qtd_perdida,
        total_recebido_vendas_centavos=total_recebido_vendas,
        total_fiado_vendas_centavos=total_fiado_vendas,
        custo_medio_unit_centavos=custo_medio_unit,
        valor_estoque_custo_centavos=valor_estoque_custo,
        preco_empate_restante_centavos=preco_empate_restante,
        total_transferencias_saida_centavos=total_transferencias_saida,
        qtd_transferida=qtd_transferida,
    )
