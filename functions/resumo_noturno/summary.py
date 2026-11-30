"""Lógica pura/orquestração do resumo noturno por owner/viagem aberta."""

from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from typing import Any

from domain.entidades import CONFIRMADO, Compra, Gasto, Perda, Venda
from domain.viagem import ResumoViagem, resumir_viagem
from functions.common.ids import normalizar_telefone
from functions.common.money import formatar_centavos_brl

_BRT = timezone(timedelta(hours=-3))


def _inicio_dia_brt_em_utc_iso(now_utc: datetime | None = None) -> str:
    agora = now_utc or datetime.now(timezone.utc)
    if agora.tzinfo is None:
        agora = agora.replace(tzinfo=timezone.utc)
    agora_brt = agora.astimezone(_BRT)
    inicio_brt = agora_brt.replace(hour=0, minute=0, second=0, microsecond=0)
    return inicio_brt.astimezone(timezone.utc).isoformat()


def _to_compra(row: dict[str, Any]) -> Compra:
    return Compra(
        id=row.get("$id"),
        owner_id=str(row.get("owner_id", "")),
        viagem_id=str(row.get("viagem_id", "")),
        parceiro_id=str(row.get("parceiro_id", "")),
        quantidade=row["quantidade"],
        preco_unit_centavos=row["preco_unit_centavos"],
        status=str(row.get("status", CONFIRMADO)),
    )


def _to_venda(row: dict[str, Any]) -> Venda:
    return Venda(
        id=row.get("$id"),
        owner_id=str(row.get("owner_id", "")),
        viagem_id=str(row.get("viagem_id", "")),
        parceiro_id=str(row.get("parceiro_id", "")),
        quantidade=row["quantidade"],
        preco_unit_centavos=row["preco_unit_centavos"],
        valor_pago_centavos=row.get("valor_pago_centavos", 0),
        vencimento=row.get("vencimento"),
        status=str(row.get("status", CONFIRMADO)),
    )


def _to_gasto(row: dict[str, Any]) -> Gasto:
    return Gasto(
        id=row.get("$id"),
        owner_id=str(row.get("owner_id", "")),
        viagem_id=str(row.get("viagem_id", "")),
        categoria=str(row.get("categoria", "outros")),
        valor_centavos=row["valor_centavos"],
        comprovante_file_id=row.get("comprovante_file_id"),
        status=str(row.get("status", CONFIRMADO)),
    )


def _to_perda(row: dict[str, Any]) -> Perda:
    return Perda(
        id=row.get("$id"),
        owner_id=str(row.get("owner_id", "")),
        viagem_id=str(row.get("viagem_id", "")),
        quantidade=row["quantidade"],
        motivo=str(row.get("motivo", "")),
        status=str(row.get("status", CONFIRMADO)),
    )


def formatar_resumo_noturno(resumo: ResumoViagem, origem: str | None = None) -> str:
    """Formata o resumo diário/viagem para WhatsApp com valores em BRL."""
    titulo = f"Resumo do dia ({origem}):" if origem else "Resumo do dia:"
    return (
        f"{titulo} "
        f"Vendas {formatar_centavos_brl(resumo.total_vendas_centavos)} | "
        f"Compras {formatar_centavos_brl(resumo.total_compras_centavos)} | "
        f"Gastos {formatar_centavos_brl(resumo.total_gastos_centavos)} | "
        f"Lucro {formatar_centavos_brl(resumo.lucro_centavos)} | "
        f"Estoque {resumo.estoque} un."
    )


def gerar_e_enviar_resumos(
    repo: Any,
    evolution: Any,
    *,
    allowed_numbers_csv: str = "",
    now_utc: datetime | None = None,
) -> list[dict[str, Any]]:
    """Calcula e envia o resumo noturno para cada owner com viagem aberta ou lançamentos do dia."""
    viagens_abertas = repo.list_viagens_abertas()
    owners_com_viagem = {
        str(v.get("owner_id", "")).strip()
        for v in viagens_abertas
        if str(v.get("owner_id", "")).strip()
    }

    resultados: list[dict[str, Any]] = []

    for viagem in viagens_abertas:
        owner_id = str(viagem.get("owner_id", "")).strip()
        viagem_id = str(viagem.get("$id", "")).strip()
        if not owner_id or not viagem_id:
            continue

        compras = [
            _to_compra(r)
            for r in repo.list_lancamentos(
                "compra", owner_id, viagem_id=viagem_id, status=CONFIRMADO
            )
        ]
        vendas = [
            _to_venda(r)
            for r in repo.list_lancamentos(
                "venda", owner_id, viagem_id=viagem_id, status=CONFIRMADO
            )
        ]
        gastos = [
            _to_gasto(r)
            for r in repo.list_lancamentos(
                "gasto", owner_id, viagem_id=viagem_id, status=CONFIRMADO
            )
        ]
        perdas = [
            _to_perda(r)
            for r in repo.list_lancamentos(
                "perda", owner_id, viagem_id=viagem_id, status=CONFIRMADO
            )
        ]

        resumo = resumir_viagem(compras, vendas, gastos, perdas, viagem_id=viagem_id)
        mensagem = formatar_resumo_noturno(resumo, origem=viagem.get("origem"))
        evolution.send_text(owner_id, mensagem)
        resultados.append(
            {
                "owner_id": owner_id,
                "viagem_id": viagem_id,
                "resumo": resumo,
                "mensagem": mensagem,
            }
        )

    inicio_dia_utc = _inicio_dia_brt_em_utc_iso(now_utc)
    owners_extra = {
        num
        for raw in (allowed_numbers_csv or "").split(",")
        if (num := normalizar_telefone(raw.strip()))
    } - owners_com_viagem

    for owner_id in sorted(owners_extra):
        compras = [
            _to_compra(r)
            for r in repo.list_lancamentos(
                "compra", owner_id, status=CONFIRMADO, created_after=inicio_dia_utc
            )
        ]
        vendas = [
            _to_venda(r)
            for r in repo.list_lancamentos(
                "venda", owner_id, status=CONFIRMADO, created_after=inicio_dia_utc
            )
        ]
        gastos = [
            _to_gasto(r)
            for r in repo.list_lancamentos(
                "gasto", owner_id, status=CONFIRMADO, created_after=inicio_dia_utc
            )
        ]
        perdas = [
            _to_perda(r)
            for r in repo.list_lancamentos(
                "perda", owner_id, status=CONFIRMADO, created_after=inicio_dia_utc
            )
        ]

        if not (compras or vendas or gastos or perdas):
            continue

        resumo = resumir_viagem(compras, vendas, gastos, perdas, viagem_id=None)
        mensagem = formatar_resumo_noturno(resumo)
        evolution.send_text(owner_id, mensagem)
        resultados.append(
            {
                "owner_id": owner_id,
                "viagem_id": None,
                "resumo": resumo,
                "mensagem": mensagem,
            }
        )

    return resultados


def handle_context(
    context: Any,
    repo: Any,
    evolution: Any,
    *,
    allowed_numbers_csv: str | None = None,
) -> Any:
    """Adapter de contexto Appwrite para ``gerar_e_enviar_resumos``."""
    csv_val = (
        allowed_numbers_csv
        if allowed_numbers_csv is not None
        else os.environ.get("ALLOWED_NUMBERS", "")
    )
    resultados = gerar_e_enviar_resumos(
        repo,
        evolution,
        allowed_numbers_csv=csv_val,
    )
    return context.res.json(
        {"ok": True, "enviados": len(resultados)},
        200,
    )
