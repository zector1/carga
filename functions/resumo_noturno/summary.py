"""Lógica pura/orquestração do resumo noturno por owner/viagem aberta."""

from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

from domain.entidades import (
    CONFIRMADO,
    ORIGEM_LANCAMENTO_NORMAL,
    ORIGEM_LANCAMENTO_TRANSFERENCIA,
    ORIGEM_MANUAL,
    Compra,
    Gasto,
    Pagamento,
    Perda,
    Venda,
)
from domain.matching import normalizar_nome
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
        viagem_id=str(row.get("viagem_id") or ""),
        parceiro_id=str(row.get("parceiro_id") or ""),
        quantidade=row["quantidade"],
        preco_unit_centavos=row["preco_unit_centavos"],
        status=str(row.get("status", CONFIRMADO)),
        origem=str(row.get("origem") or ORIGEM_LANCAMENTO_NORMAL),
    )


def _to_venda(row: dict[str, Any]) -> Venda:
    return Venda(
        id=row.get("$id"),
        owner_id=str(row.get("owner_id", "")),
        viagem_id=str(row.get("viagem_id") or ""),
        parceiro_id=str(row.get("parceiro_id") or ""),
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
        viagem_id=str(row.get("viagem_id") or ""),
        categoria=str(row.get("categoria", "outros")),
        valor_centavos=row["valor_centavos"],
        comprovante_file_id=row.get("comprovante_file_id"),
        status=str(row.get("status", CONFIRMADO)),
    )


def _to_perda(row: dict[str, Any]) -> Perda:
    return Perda(
        id=row.get("$id"),
        owner_id=str(row.get("owner_id", "")),
        viagem_id=str(row.get("viagem_id") or ""),
        quantidade=row["quantidade"],
        motivo=str(row.get("motivo") or ""),
        status=str(row.get("status", CONFIRMADO)),
        origem=str(row.get("origem") or ORIGEM_LANCAMENTO_NORMAL),
        valor_centavos=int(row.get("valor_centavos") or 0),
    )


def _to_pagamento(row: dict[str, Any]) -> Pagamento:
    return Pagamento(
        id=row.get("$id"),
        owner_id=str(row.get("owner_id", "")),
        venda_id=str(row.get("venda_id") or ""),
        valor_centavos=row["valor_centavos"],
        data=str(row.get("data", "")),
        origem=str(row.get("origem") or ORIGEM_MANUAL),
        parceiro_id=(str(row["parceiro_id"]) if row.get("parceiro_id") else None),
        status=str(row.get("status", CONFIRMADO)),
    )


@dataclass(frozen=True)
class ItemDia:
    """Lançamento confirmado do dia numerado para lista noturna e desfaz alvo."""

    indice: int
    tabela: str
    doc_id: str
    created_at: str
    resumo_linha: str
    texto_busca: str


def _formatar_item_dia(
    tabela: str,
    row: dict[str, Any],
    parceiros_nome: dict[str, str],
    parceiros_busca: dict[str, str],
) -> tuple[str, str]:
    pid = str(row.get("parceiro_id") or "").strip()
    parceiro_nome = parceiros_nome.get(pid, "")
    parceiro_busca = parceiros_busca.get(pid, parceiro_nome)

    if tabela == "compra":
        qtd = int(row.get("quantidade") or 0)
        preco = int(row.get("preco_unit_centavos") or 0)
        total = qtd * preco
        sufixo = f" ({parceiro_nome})" if parceiro_nome else ""
        resumo_linha = (
            f"🛒 Compra{sufixo}: {qtd} un · {formatar_centavos_brl(total)}"
        )
        texto_busca = normalizar_nome(f"compra {parceiro_busca}")
        return resumo_linha, texto_busca

    if tabela == "venda":
        qtd = int(row.get("quantidade") or 0)
        preco = int(row.get("preco_unit_centavos") or 0)
        total = qtd * preco
        sufixo = f" ({parceiro_nome})" if parceiro_nome else ""
        resumo_linha = (
            f"💰 Venda{sufixo}: {qtd} un · {formatar_centavos_brl(total)}"
        )
        texto_busca = normalizar_nome(f"venda {parceiro_busca}")
        return resumo_linha, texto_busca

    if tabela == "gasto":
        cat = str(row.get("categoria") or "outros").strip() or "outros"
        val = int(row.get("valor_centavos") or 0)
        resumo_linha = f"⛽ Gasto ({cat}): {formatar_centavos_brl(val)}"
        texto_busca = normalizar_nome(f"gasto {cat}")
        return resumo_linha, texto_busca

    if tabela == "perda":
        qtd = int(row.get("quantidade") or 0)
        motivo = str(row.get("motivo") or "").strip()
        sufixo = f" ({motivo})" if motivo else ""
        resumo_linha = f"📉 Perda{sufixo}: {qtd} un"
        texto_busca = normalizar_nome(f"perda {motivo}")
        return resumo_linha, texto_busca

    # pagamento
    val = int(row.get("valor_centavos") or 0)
    sufixo = f" ({parceiro_nome})" if parceiro_nome else ""
    resumo_linha = f"💵 Pagamento{sufixo}: {formatar_centavos_brl(val)}"
    texto_busca = normalizar_nome(f"pagamento {parceiro_busca}")
    return resumo_linha, texto_busca


def listar_lancamentos_do_dia(
    repo: Any,
    owner_id: str,
    *,
    now_utc: datetime | None = None,
) -> list[ItemDia]:
    """Lista lançamentos confirmados do dia (BRT) nas 5 tabelas, ignorando transferências."""
    inicio_dia_utc = _inicio_dia_brt_em_utc_iso(now_utc)

    parceiros_nome: dict[str, str] = {}
    parceiros_busca: dict[str, str] = {}
    if hasattr(repo, "list_parceiros"):
        for p in repo.list_parceiros(owner_id) or []:
            pid = str(p.get("$id") or p.get("id") or "").strip()
            nome = str(p.get("nome") or "").strip()
            if not pid or not nome:
                continue
            parceiros_nome[pid] = nome
            apelidos_raw = p.get("apelidos") or ()
            if isinstance(apelidos_raw, str):
                apelidos = [apelidos_raw]
            else:
                apelidos = [str(a) for a in apelidos_raw if a]
            parceiros_busca[pid] = " ".join([nome, *apelidos])

    candidatos: list[tuple[str, str, str, dict[str, Any]]] = []
    for tabela in ("compra", "venda", "gasto", "perda", "pagamento"):
        rows = repo.list_lancamentos(
            tabela,
            owner_id,
            status=CONFIRMADO,
            created_after=inicio_dia_utc,
        )
        for row in rows:
            if str(row.get("origem") or "") == ORIGEM_LANCAMENTO_TRANSFERENCIA:
                continue
            doc_id = str(row.get("$id") or row.get("id") or "").strip()
            created_at = str(row.get("$createdAt") or "")
            candidatos.append((created_at, tabela, doc_id, row))

    candidatos.sort(key=lambda entry: (entry[0], entry[1], entry[2]))

    itens: list[ItemDia] = []
    for indice, (created_at, tabela, doc_id, row) in enumerate(candidatos, start=1):
        resumo_linha, texto_busca = _formatar_item_dia(
            tabela, row, parceiros_nome, parceiros_busca
        )
        itens.append(
            ItemDia(
                indice=indice,
                tabela=tabela,
                doc_id=doc_id,
                created_at=created_at,
                resumo_linha=resumo_linha,
                texto_busca=texto_busca,
            )
        )
    return itens


def formatar_resumo_noturno(
    resumo: ResumoViagem,
    origem: str | None = None,
    *,
    itens_dia: list[ItemDia] | None = None,
) -> str:
    """Formata o resumo diário/viagem para WhatsApp com valores em BRL."""
    titulo = f"Resumo da viagem ({origem}):" if origem else "Resumo do dia:"
    primeira_linha = (
        f"{titulo} "
        f"Vendas {formatar_centavos_brl(resumo.total_vendas_centavos)} | "
        f"Compras {formatar_centavos_brl(resumo.total_compras_centavos)} | "
        f"Gastos {formatar_centavos_brl(resumo.total_gastos_centavos)} | "
        f"Lucro {formatar_centavos_brl(resumo.lucro_centavos)} | "
        f"Estoque {resumo.estoque} un."
    )
    if not itens_dia:
        return primeira_linha

    linhas_itens = "\n".join(f"{item.indice}. {item.resumo_linha}" for item in itens_dia)
    return (
        f"{primeira_linha}\n\n"
        "📋 *Lançamentos de hoje* (_mande_ `desfaz N` _para cancelar_):\n"
        f"{linhas_itens}"
    )


def gerar_e_enviar_resumos(
    repo: Any,
    evolution: Any,
    *,
    allowed_numbers_csv: str = "",
    now_utc: datetime | None = None,
) -> list[dict[str, Any]]:
    """Calcula e envia o resumo noturno para cada owner com viagem aberta ou lançamentos do dia."""
    allowed_owners = {
        num
        for raw in (allowed_numbers_csv or "").split(",")
        if (num := normalizar_telefone(raw.strip()))
    }
    viagens_abertas = [
        v
        for v in repo.list_viagens_abertas()
        if not allowed_owners or str(v.get("owner_id", "")).strip() in allowed_owners
    ]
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
        itens_dia = listar_lancamentos_do_dia(repo, owner_id, now_utc=now_utc)
        mensagem = formatar_resumo_noturno(
            resumo, origem=viagem.get("origem"), itens_dia=itens_dia
        )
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
    owners_extra = allowed_owners - owners_com_viagem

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
        itens_dia = listar_lancamentos_do_dia(repo, owner_id, now_utc=now_utc)
        mensagem = formatar_resumo_noturno(resumo, itens_dia=itens_dia)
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
