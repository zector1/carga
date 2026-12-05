"""Cálculo puro de saldos de fiado (contas a receber e créditos) por cliente."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from domain.entidades import CONFIRMADO, Pagamento, Venda


@dataclass(frozen=True)
class ResumoFiadoCliente:
    """Consolidado de fiado (em centavos inteiros) de um cliente."""

    parceiro_id: str
    total_vendido_centavos: int
    total_pago_na_venda_centavos: int
    total_pagamentos_centavos: int
    saldo_devedor_centavos: int
    credito_centavos: int


@dataclass(frozen=True)
class ResumoFiadoGeral:
    """Consolidado geral de fiado entre todos os clientes elegíveis."""

    total_em_aberto_centavos: int
    por_cliente: dict[str, ResumoFiadoCliente]


def _parceiro_valido(pid: str | None, filtro_parceiro_id: str | None) -> bool:
    if pid is None or not pid.strip():
        return False
    if filtro_parceiro_id is not None and pid != filtro_parceiro_id:
        return False
    return True


def calcular_fiado(
    vendas: Iterable[Venda],
    pagamentos: Iterable[Pagamento],
    parceiro_id: str | None = None,
) -> ResumoFiadoGeral:
    """Calcula o fiado em aberto e eventuais créditos por cliente (somente CONFIRMADO)."""
    vendido_por_cliente: dict[str, int] = {}
    pago_na_venda_por_cliente: dict[str, int] = {}
    pagamentos_por_cliente: dict[str, int] = {}
    clientes_ids: set[str] = set()

    for venda in vendas:
        if venda.status != CONFIRMADO:
            continue
        if not _parceiro_valido(venda.parceiro_id, parceiro_id):
            continue
        pid = venda.parceiro_id
        clientes_ids.add(pid)
        vendido_por_cliente[pid] = (
            vendido_por_cliente.get(pid, 0)
            + venda.quantidade * venda.preco_unit_centavos
        )
        pago_na_venda_por_cliente[pid] = (
            pago_na_venda_por_cliente.get(pid, 0) + venda.valor_pago_centavos
        )

    for pagamento in pagamentos:
        if pagamento.status != CONFIRMADO:
            continue
        if not _parceiro_valido(pagamento.parceiro_id, parceiro_id):
            continue
        pid = pagamento.parceiro_id
        assert pid is not None
        clientes_ids.add(pid)
        pagamentos_por_cliente[pid] = (
            pagamentos_por_cliente.get(pid, 0) + pagamento.valor_centavos
        )

    por_cliente: dict[str, ResumoFiadoCliente] = {}
    for pid in sorted(clientes_ids):
        total_vendido = vendido_por_cliente.get(pid, 0)
        total_pago_na_venda = pago_na_venda_por_cliente.get(pid, 0)
        total_pagamentos = pagamentos_por_cliente.get(pid, 0)
        saldo_devedor = max(
            0, total_vendido - total_pago_na_venda - total_pagamentos
        )
        credito = max(
            0, total_pago_na_venda + total_pagamentos - total_vendido
        )
        por_cliente[pid] = ResumoFiadoCliente(
            parceiro_id=pid,
            total_vendido_centavos=total_vendido,
            total_pago_na_venda_centavos=total_pago_na_venda,
            total_pagamentos_centavos=total_pagamentos,
            saldo_devedor_centavos=saldo_devedor,
            credito_centavos=credito,
        )

    total_em_aberto = sum(c.saldo_devedor_centavos for c in por_cliente.values())
    return ResumoFiadoGeral(
        total_em_aberto_centavos=total_em_aberto,
        por_cliente=por_cliente,
    )
