"""Lógica pura/orquestração do processamento de mensagens do WhatsApp."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from rapidfuzz import fuzz

from domain.aritmetica import div_arred
from domain.entidades import (
    CANCELADO,
    CONFIRMADO,
    ORIGEM_LANCAMENTO_NORMAL,
    ORIGEM_LANCAMENTO_TRANSFERENCIA,
    ORIGEM_MANUAL,
    PENDENTE,
    TIPO_CLIENTE,
    TIPO_FORNECEDOR,
    VIAGEM_ABERTA,
    VIAGEM_ENCERRADA,
    Compra,
    Gasto,
    Pagamento,
    Parceiro,
    Perda,
    Venda,
    normalizar_unidade,
)
from domain.fiado import calcular_fiado
from domain.matching import encontrar_parceiro, normalizar_nome
from domain.transferencia import (
    calcular_transferencia_sobra,
    produtos_sao_compativeis,
)
from domain.viagem import MetricasViagem, calcular_metricas_viagem
from functions.common.gemini_extractor import (
    TIPOS_LANCAMENTO,
    ExtractionValidationError,
    ExtracaoResultado,
    validar_json_extracao,
)
from functions.common.ids import build_appwrite_id
from functions.common.money import formatar_centavos_brl, parse_brl_para_centavos
from functions.resumo_noturno.summary import (
    _BRT,
    ItemDia,
    _inicio_dia_brt_em_utc_iso,
    _to_compra,
    _to_gasto,
    _to_pagamento,
    _to_perda,
    _to_venda,
    listar_lancamentos_do_dia,
)

ESTADO_AGUARDANDO = "aguardando_confirmacao"
ESTADO_OCIOSA = "ociosa"

LIMITE_GASTO_CENTAVOS = 500_000
LIMITE_OPERACAO_CENTAVOS = 5_000_000

_CMDS_CONFIRMAR = frozenset(
    {
        "sim",
        "s",
        "confirma",
        "confirmar",
        "ok",
        "pode",
        "pode lancar",
        "sim pode",
        "isso",
        "isso mesmo",
        "beleza",
        "blz",
        "certo",
        "fechado",
        "manda",
        "positivo",
    }
)
_CMDS_CANCELAR = frozenset({"desfaz", "desfazer", "cancela", "cancelar", "nao"})
_CMDS_DESFAZER_OCIOSO = frozenset({"desfaz", "desfazer", "cancela", "cancelar"})
_CMDS_GUIA = frozenset(
    {"oi", "ola", "bom dia", "boa tarde", "boa noite", "ajuda", "menu", "comandos", "help"}
)
_CMDS_RESUMO = frozenset({"resumo", "saldo", "estoque", "viagem"})
_CMDS_FIADO = frozenset({"fiado", "devedores", "cobranca", "quem deve"})
_CMDS_HOJE = frozenset({"hoje", "lista", "lancamentos"})
_ARTIGOS_DESFAZ = ("o ", "a ", "os ", "as ", "do ", "da ", "dos ", "das ")

_PREFIXOS_ABRIR_VIAGEM = ("nova viagem", "abrir viagem", "comecar viagem")
_CMDS_ENCERRAR_VIAGEM = frozenset({"encerrar viagem", "fechar viagem"})
_CMDS_REABRIR_VIAGEM = frozenset({"reabrir viagem"})

_CATEGORIAS_GERAIS = frozenset(
    {"pneu", "ipva", "seguro", "manutencao", "oficina", "licenciamento", "documento"}
)

_MSG_AGUARDANDO_LEMBRETE = (
    "ℹ️ Ainda há um lançamento aguardando sua resposta. "
    "Responda *sim* para confirmar ou *desfaz* para cancelar."
)
_MSG_DESCONHECIDO = "👍 Entendi! Se quiser registrar algo ou ver o menu, mande `ajuda`."
_MSG_SEM_VIAGEM_ESTOQUE = (
    "⚠️ Não há viagem aberta com estoque no momento. "
    "Abra uma viagem ou registre uma compra primeiro."
)


def _mensagem_guia() -> str:
    return (
        "🚚 *Carga — Assistente de Viagem*\n"
        "_Controle sua carga por áudio ou texto, sem digitação._\n\n"
        "📋 *Lançamentos*\n"
        "🛒 *Compra*    → _\"comprei 100 caixas a 2,15 do Seu João\"_\n"
        "💰 *Venda*     → _\"vendi 50 caixas a 3,50 pro Mercado Central\"_\n"
        "⛽ *Gasto*     → _\"gastei 180 de diesel\"_\n"
        "📉 *Perda*     → _\"perdi 10 caixas estragadas\"_\n"
        "💵 *Pagamento* → _\"recebi 500 do Mercado Central\"_\n\n"
        "🛣️ *Viagens*\n"
        "🟢 `nova viagem [origem]` — _Abre uma nova viagem_\n"
        "🏁 `encerrar viagem`      — _Fecha a viagem atual com resumo_\n"
        "🔓 `reabrir viagem`       — _Reabre a última viagem encerrada_\n\n"
        "⚡ *Comandos rápidos*\n"
        "📊 `resumo`   — _Lucro, compras, vendas e gastos da viagem_\n"
        "📦 `estoque`  — _Saldo atual confirmado_\n"
        "💳 `fiado`    — _Quem deve e total em aberto (`fiado <cliente>`)_\n"
        "📋 `hoje`     — _Lista numerada dos lançamentos do dia_\n"
        "↩️ `desfaz`   — _Cancela o último item (ou `desfaz 2` / `desfaz diesel`)_\n"
        "❓ `ajuda`    — _Mostra este menu novamente_"
    )


def _normalizar_comando(texto: str) -> str:
    limpo = texto.strip()
    if limpo == "?":
        return "ajuda"
    if "👍" in limpo and len(limpo) <= 4:
        return "sim"
    return normalizar_nome(texto)


def _extrair_comando_fiado(texto: str) -> tuple[bool, str | None]:
    cmd = _normalizar_comando(texto)
    if cmd in _CMDS_FIADO:
        return True, None
    if cmd.startswith("fiado "):
        partes = texto.strip().split(None, 1)
        nome = partes[1].strip() if len(partes) >= 2 else ""
        if nome:
            return True, nome
    return False, None


def _extrair_alvo_desfaz(texto: str) -> tuple[int | None, str | None] | None:
    partes = texto.strip().split(None, 1)
    if len(partes) < 2:
        return None
    if normalizar_nome(partes[0]) not in _CMDS_DESFAZER_OCIOSO:
        return None
    arg_raw = partes[1].strip()
    if not arg_raw:
        return None
    sem_hash = arg_raw.lstrip("#").strip()
    if sem_hash.isdigit():
        return int(sem_hash), None

    termo = arg_raw
    termo_lower = termo.lower()
    for art in _ARTIGOS_DESFAZ:
        if termo_lower.startswith(art) and len(termo) > len(art):
            termo = termo[len(art) :].strip()
            break
    sem_hash_termo = termo.lstrip("#").strip()
    if sem_hash_termo.isdigit():
        return int(sem_hash_termo), None
    if not termo:
        return None
    return None, termo


def _extrair_comando_viagem_direto(texto: str) -> tuple[str, str | None] | None:
    cmd = _normalizar_comando(texto)
    if cmd in _CMDS_ENCERRAR_VIAGEM:
        return "encerrar_viagem", None
    if cmd in _CMDS_REABRIR_VIAGEM:
        return "reabrir_viagem", None
    for prefixo in _PREFIXOS_ABRIR_VIAGEM:
        if cmd == prefixo:
            return "abrir_viagem", None
        if cmd.startswith(prefixo + " "):
            partes = texto.strip().split(None, 2)
            origem_bruta = partes[2].strip() if len(partes) >= 3 else ""
            lower_bruta = origem_bruta.lower()
            for prep in ("para ", "pra "):
                if lower_bruta.startswith(prep) and len(origem_bruta) > len(prep):
                    origem_bruta = origem_bruta[len(prep) :].strip()
                    break
            return "abrir_viagem", (origem_bruta or None)
    return None


def _parse_now_utc(now_iso: str) -> datetime:
    iso = now_iso.replace("Z", "+00:00")
    dt = datetime.fromisoformat(iso)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _parse_now_brt(now_iso: str) -> datetime:
    return _parse_now_utc(now_iso).astimezone(_BRT)


def _data_brt_iso(now_iso: str) -> str:
    return _parse_now_brt(now_iso).strftime("%Y-%m-%d")


def _origem_padrao_brt(now_iso: str) -> str:
    return f"Viagem {_parse_now_brt(now_iso).strftime('%d/%m')}"


def _parse_json_safe(raw: Any) -> dict[str, Any]:
    if isinstance(raw, dict):
        return dict(raw)
    if isinstance(raw, str) and raw.strip():
        try:
            parsed = json.loads(raw)
            return parsed if isinstance(parsed, dict) else {}
        except json.JSONDecodeError:
            return {}
    return {}


def _extracao_to_dict(extracao: ExtracaoResultado) -> dict[str, Any]:
    raw_payload = dict(extracao.raw_json or {})
    if not raw_payload:
        raw_payload = {
            "tipo": extracao.tipo,
            "itens": [
                {
                    "produto": i.produto,
                    "quantidade": i.quantidade,
                    "preco_unit_centavos": i.preco_unit_centavos,
                    "valor_centavos": i.valor_centavos,
                }
                for i in extracao.itens
            ],
            "parceiro_nome": extracao.parceiro_nome,
            "categoria": extracao.categoria,
            "motivo": extracao.motivo,
            "valor_centavos": extracao.valor_centavos,
            "valor_pago_centavos": extracao.valor_pago_centavos,
            "vencimento": extracao.vencimento,
            "transcricao": extracao.transcricao,
            "origem": extracao.origem,
            "unidade": extracao.unidade,
        }
    else:
        if extracao.parceiro_nome is not None:
            raw_payload["parceiro_nome"] = extracao.parceiro_nome
        if extracao.origem is not None:
            raw_payload.setdefault("origem", extracao.origem)
        if extracao.unidade is not None:
            raw_payload.setdefault("unidade", extracao.unidade)
    return raw_payload


def _extrair_produto_principal(extracao: ExtracaoResultado) -> str | None:
    for item in extracao.itens:
        if item.produto and item.produto.strip():
            return item.produto.strip()
    return None


def _parse_body(req: Any) -> dict[str, Any] | None:
    raw_body = getattr(req, "body", None)
    if isinstance(raw_body, dict):
        return raw_body
    if isinstance(raw_body, bytes):
        raw_body = raw_body.decode("utf-8")
    if isinstance(raw_body, str) and raw_body.strip():
        try:
            parsed = json.loads(raw_body)
            return parsed if isinstance(parsed, dict) else None
        except json.JSONDecodeError:
            return None
    body_json = getattr(req, "body_json", None)
    if isinstance(body_json, dict):
        return body_json
    return None


def _extrair_texto_e_audio(data: dict[str, Any]) -> tuple[str | None, bool]:
    message = data.get("message") or {}
    message_type = str(data.get("messageType") or "")

    if message_type in {"audioMessage", "pttMessage"} or "audioMessage" in message:
        return None, True

    texto = message.get("conversation")
    if isinstance(texto, str) and texto.strip():
        return texto.strip(), False

    ext = message.get("extendedTextMessage") or {}
    if isinstance(ext, dict):
        ext_text = ext.get("text")
        if isinstance(ext_text, str) and ext_text.strip():
            return ext_text.strip(), False

    return None, False


def _row_to_parceiro(row: dict[str, Any]) -> Parceiro:
    apelidos_raw = row.get("apelidos") or ()
    apelidos = (
        tuple(str(a) for a in apelidos_raw)
        if not isinstance(apelidos_raw, str)
        else (apelidos_raw,)
    )
    return Parceiro(
        id=row.get("$id") or row.get("id"),
        owner_id=str(row.get("owner_id", "")),
        tipo=str(row.get("tipo", TIPO_CLIENTE)),
        nome=str(row.get("nome", "")),
        nome_normalizado=str(row.get("nome_normalizado", "")),
        apelidos=apelidos,
        telefone=row.get("telefone"),
        lat=row.get("lat"),
        lng=row.get("lng"),
    )


def _atualizar_status_lancamento_raw(
    repo: Any, raw_id: str, novo_status: str
) -> dict[str, Any] | None:
    raw_doc = repo.get_record("lancamento_raw", raw_id)
    if raw_doc is None:
        return None
    for ref in raw_doc.get("referencia_ids") or []:
        if isinstance(ref, str) and ":" in ref:
            colecao, doc_id = ref.split(":", 1)
            repo.update_record(colecao, doc_id, {"status": novo_status})
    if novo_status == CANCELADO:
        payload = _parse_json_safe(raw_doc.get("json_llm"))
        auto_viagem_id = payload.get("_viagem_auto_id")
        if isinstance(auto_viagem_id, str) and auto_viagem_id:
            viagem_doc = repo.get_record("viagem", auto_viagem_id)
            if viagem_doc is not None and viagem_doc.get("status") == VIAGEM_ABERTA:
                repo.update_record("viagem", auto_viagem_id, {"status": VIAGEM_ENCERRADA})
    return repo.update_record("lancamento_raw", raw_id, {"status": novo_status})


def _verificar_valor_fora_padrao(
    repo: Any,
    owner_id: str,
    viagem_id: str | None,
    extracao: ExtracaoResultado,
) -> str | None:
    """Retorna motivo legível se o lançamento exigir confirmação explícita."""
    tipo = extracao.tipo
    if tipo == "gasto":
        total = (
            extracao.valor_centavos
            if extracao.valor_centavos is not None
            else sum(item.valor_centavos or 0 for item in extracao.itens)
        )
        if total > LIMITE_GASTO_CENTAVOS:
            return f"valor acima do limite ({formatar_centavos_brl(total)})"
        return None

    if tipo == "pagamento":
        total = (
            extracao.valor_centavos
            if extracao.valor_centavos is not None
            else sum(item.valor_centavos or 0 for item in extracao.itens)
        )
        if total > LIMITE_OPERACAO_CENTAVOS:
            return f"valor acima do limite ({formatar_centavos_brl(total)})"
        return None

    if tipo in {"compra", "venda"}:
        total = sum(
            (item.quantidade or 0) * (item.preco_unit_centavos or 0)
            for item in extracao.itens
        )
        if total > LIMITE_OPERACAO_CENTAVOS:
            return f"valor total acima do limite ({formatar_centavos_brl(total)})"

        if viagem_id:
            anteriores = repo.list_lancamentos(
                tipo, owner_id, viagem_id=viagem_id, status=CONFIRMADO
            )
            if anteriores:
                total_qtd = sum(int(r.get("quantidade", 0)) for r in anteriores)
                total_val = sum(
                    int(r.get("quantidade", 0)) * int(r.get("preco_unit_centavos", 0))
                    for r in anteriores
                )
                if total_qtd > 0:
                    media = div_arred(total_val, total_qtd)
                else:
                    precos = [int(r.get("preco_unit_centavos", 0)) for r in anteriores]
                    media = div_arred(sum(precos), len(precos))
                if media > 0:
                    for item in extracao.itens:
                        preco = item.preco_unit_centavos or 0
                        if abs(preco - media) * 100 > 30 * media:
                            return (
                                f"preço {formatar_centavos_brl(preco)} difere mais de 30% "
                                f"da média ({formatar_centavos_brl(media)})"
                            )
        return None

    return None


def _formatar_confirmacao_uma_linha(
    extracao: ExtracaoResultado,
    parceiro_nome: str | None,
    *,
    auto_confirmado: bool = True,
    motivo_alerta: str | None = None,
    gasto_geral: bool = False,
    unidade: str | None = None,
    viagem_auto_origem: str | None = None,
    nota_saldo: str | None = None,
) -> str:
    tipo = extracao.tipo
    un = normalizar_unidade(unidade) or normalizar_unidade(extracao.unidade) or "un"
    alerta = f"⚠️ *Atenção ({motivo_alerta})!* " if motivo_alerta else ""

    if tipo in {"compra", "venda"}:
        qtd_total = sum(item.quantidade or 0 for item in extracao.itens)
        total_centavos = sum(
            (item.quantidade or 0) * (item.preco_unit_centavos or 0)
            for item in extracao.itens
        )
        prep = "de" if tipo == "compra" else "para"
        alvo = f" {prep} *{parceiro_nome}*" if parceiro_nome else ""
        if len(extracao.itens) == 1:
            unit_str = formatar_centavos_brl(extracao.itens[0].preco_unit_centavos or 0)
            detalhe = (
                f"{qtd_total} {un}{alvo} a {unit_str} "
                f"(_total {formatar_centavos_brl(total_centavos)}_)"
            )
        else:
            detalhe = (
                f"{qtd_total} {un} em {len(extracao.itens)} itens{alvo} "
                f"(_total {formatar_centavos_brl(total_centavos)}_)"
            )
        nota_auto = (
            f" _(viagem {viagem_auto_origem} aberta automaticamente)_"
            if viagem_auto_origem
            else ""
        )
        if auto_confirmado and tipo == "compra":
            msg = (
                f"✅ *Compra registrada!* {detalhe}{nota_auto}. "
                f"_Se precisar cancelar, responda_ `desfaz`."
            )
        elif auto_confirmado and tipo == "venda":
            msg = (
                f"✅ *Venda registrada!* {detalhe}. "
                f"_Se precisar cancelar, responda_ `desfaz`."
            )
        elif tipo == "compra":
            msg = (
                f"{alerta}🛒 *Compra:* {detalhe}{nota_auto}. "
                f"_Responda *sim* para confirmar ou *desfaz* para cancelar._"
            )
        else:
            msg = (
                f"{alerta}💰 *Venda:* {detalhe}. "
                f"_Responda *sim* para confirmar ou *desfaz* para cancelar._"
            )
    elif tipo == "gasto":
        valores = [
            item.valor_centavos for item in extracao.itens if item.valor_centavos is not None
        ]
        total = (
            extracao.valor_centavos
            if extracao.valor_centavos is not None
            else sum(valores)
        )
        cat = extracao.categoria or "outros"
        if auto_confirmado and gasto_geral:
            msg = (
                f"🛠️ *Gasto geral registrado!* ({cat}): {formatar_centavos_brl(total)}. "
                f"_Se precisar cancelar, responda_ `desfaz`."
            )
        elif auto_confirmado:
            msg = (
                f"✅ *Gasto ({cat}) registrado!* {formatar_centavos_brl(total)}. "
                f"_Se precisar cancelar, responda_ `desfaz`."
            )
        else:
            prefixo = "Gasto geral" if gasto_geral else "Gasto"
            msg = (
                f"{alerta}⛽ *{prefixo} ({cat}):* {formatar_centavos_brl(total)}. "
                f"_Responda *sim* para confirmar ou *desfaz* para cancelar._"
            )
    elif tipo == "perda":
        qtd_total = sum(item.quantidade or 0 for item in extracao.itens)
        motivo = f" ({extracao.motivo})" if extracao.motivo else ""
        if auto_confirmado:
            msg = (
                f"✅ *Perda registrada!* {qtd_total} {un}{motivo}. "
                f"_Se precisar cancelar, responda_ `desfaz`."
            )
        else:
            msg = (
                f"{alerta}📉 *Perda:* {qtd_total} {un}{motivo}. "
                f"_Responda *sim* para confirmar ou *desfaz* para cancelar._"
            )
    else:
        valores = [
            item.valor_centavos for item in extracao.itens if item.valor_centavos is not None
        ]
        total = (
            extracao.valor_centavos
            if extracao.valor_centavos is not None
            else sum(valores)
        )
        alvo = f" de *{parceiro_nome}*" if parceiro_nome else ""
        nota = f" {nota_saldo}" if nota_saldo else ""
        if auto_confirmado:
            msg = (
                f"✅ *Pagamento registrado!* {formatar_centavos_brl(total)}{alvo}{nota}. "
                f"_Se precisar cancelar, responda_ `desfaz`."
            )
        else:
            msg = (
                f"{alerta}💵 *Pagamento{alvo}:* {formatar_centavos_brl(total)}. "
                f"_Responda *sim* para confirmar ou *desfaz* para cancelar._"
            )

    return " ".join(msg.split())


def _resolver_parceiro(
    repo: Any,
    owner_id: str,
    extracao: ExtracaoResultado,
) -> tuple[Parceiro | None, str | None]:
    """Faz matching via ``domain.matching``. Retorna ``(parceiro, pergunta_whatsapp)``."""
    precisa_parceiro = extracao.tipo in {"compra", "venda"}
    nome_informado = (extracao.parceiro_nome or "").strip()

    if not precisa_parceiro and not nome_informado:
        return None, None

    tipo_parceiro = TIPO_FORNECEDOR if extracao.tipo == "compra" else TIPO_CLIENTE

    if not nome_informado:
        papel = "fornecedor" if tipo_parceiro == TIPO_FORNECEDOR else "cliente"
        return None, f"👤 Qual é o nome do *{papel}*?"

    parceiros = [_row_to_parceiro(r) for r in repo.list_parceiros(owner_id)]
    resultado = encontrar_parceiro(nome_informado, parceiros, tipo=tipo_parceiro)

    if resultado.ambiguo:
        nomes = ", ".join(p.nome for p, _ in resultado.candidatos[:3])
        return (
            None,
            f"👥 Encontrei mais de um parceiro parecido (*{nomes}*). _Qual deles você quis dizer?_",
        )

    if resultado.parceiro is None:
        papel = "fornecedor" if tipo_parceiro == TIPO_FORNECEDOR else "cliente"
        return (
            None,
            f"🔎 Não encontrei *{nome_informado}* no cadastro.\n"
            f"_Responda_ `sim` _para cadastrar como novo {papel}, digite outro nome ou_ `desfaz` _para cancelar._",
        )

    return resultado.parceiro, None


def _salvar_rascunho_generico(
    repo: Any,
    owner_id: str,
    mensagem_id: str,
    payload: dict[str, Any],
    transcricao: str,
    now_iso: str,
) -> str:
    lanc_raw_id = build_appwrite_id(f"raw_{mensagem_id}")
    repo.create_record_idempotent(
        "lancamento_raw",
        lanc_raw_id,
        {
            "owner_id": owner_id,
            "mensagem_id": mensagem_id,
            "transcricao": transcricao,
            "json_llm": json.dumps(payload, ensure_ascii=False),
            "status": PENDENTE,
            "referencia_ids": [],
        },
    )
    repo.upsert_conversa(
        owner_id=owner_id,
        estado=ESTADO_AGUARDANDO,
        ultimo_lancamento_raw_id=lanc_raw_id,
        atualizado_em=now_iso,
    )
    return lanc_raw_id


def _salvar_rascunho_parceiro(
    repo: Any,
    owner_id: str,
    mensagem_id: str,
    extracao: ExtracaoResultado,
    texto_original: str | None,
    now_iso: str,
) -> str:
    raw_payload = _extracao_to_dict(extracao)
    return _salvar_rascunho_generico(
        repo=repo,
        owner_id=owner_id,
        mensagem_id=mensagem_id,
        payload=raw_payload,
        transcricao=extracao.transcricao or texto_original or "",
        now_iso=now_iso,
    )


def _verificar_valores_faltantes(extracao: ExtracaoResultado) -> str | None:
    """Retorna pergunta ao usuário se faltarem valores numéricos obrigatórios no lançamento."""
    tipo = extracao.tipo
    if tipo in {"compra", "venda"}:
        acao_lbl = "compra" if tipo == "compra" else "venda"
        parceiro_lbl = (
            f" ({extracao.parceiro_nome.strip()})"
            if extracao.parceiro_nome and extracao.parceiro_nome.strip()
            else ""
        )
        if not extracao.itens:
            return (
                f"Quais foram a quantidade e o preço unitário dessa {acao_lbl}{parceiro_lbl}?\n"
                "_Ex.: `300 a 3,50`_"
            )
        falta_qtd = any(item.quantidade is None for item in extracao.itens)
        falta_preco = any(item.preco_unit_centavos is None for item in extracao.itens)
        if falta_qtd and falta_preco:
            return (
                f"Quais foram a quantidade e o preço unitário dessa {acao_lbl}{parceiro_lbl}?\n"
                "_Ex.: `300 a 3,50`_"
            )
        if falta_qtd:
            return f"Qual foi a quantidade dessa {acao_lbl}{parceiro_lbl}?"
        if falta_preco:
            item0 = extracao.itens[0]
            prod = (item0.produto or "").strip()
            un = normalizar_unidade(extracao.unidade)
            qtd_desc = f"{item0.quantidade}"
            if prod:
                qtd_desc = f"{qtd_desc} {prod}"
            elif un:
                qtd_desc = f"{qtd_desc} {un}"
            return (
                f"Qual foi o preço unitário (ou valor total) dessa {acao_lbl} "
                f"de *{qtd_desc}*{parceiro_lbl}?\n"
                "_Ex.: `3,50` por unidade ou `1050 total`_"
            )
        return None

    if tipo == "perda":
        if not extracao.itens or any(item.quantidade is None for item in extracao.itens):
            return "Qual foi a quantidade da perda?"
        return None

    if tipo in {"gasto", "pagamento"}:
        has_top = extracao.valor_centavos is not None
        has_itens = bool(extracao.itens) and all(
            item.valor_centavos is not None for item in extracao.itens
        )
        if not has_top and not has_itens:
            lbl = "gasto" if tipo == "gasto" else "pagamento"
            return f"Qual foi o valor desse {lbl}?"
        return None

    return None


def _mesclar_extracao_valores(
    raw_dict: dict[str, Any],
    nova: ExtracaoResultado,
) -> dict[str, Any]:
    """Mescla campos numéricos recém-extraídos em um rascunho incompleto."""
    atualizado = dict(raw_dict)
    tipo = str(atualizado.get("tipo") or "")
    itens_atuais = [dict(it) for it in (atualizado.get("itens") or [])]

    if tipo in {"compra", "venda", "perda"}:
        if not itens_atuais and nova.itens:
            itens_atuais = [
                {
                    "produto": it.produto,
                    "quantidade": it.quantidade,
                    "preco_unit_centavos": it.preco_unit_centavos,
                    "valor_centavos": it.valor_centavos,
                }
                for it in nova.itens
            ]
        elif itens_atuais and nova.itens:
            for idx, it_atual in enumerate(itens_atuais):
                it_novo = nova.itens[idx] if idx < len(nova.itens) else nova.itens[0]
                if it_atual.get("quantidade") is None and it_novo.quantidade is not None:
                    it_atual["quantidade"] = it_novo.quantidade
                if (
                    it_atual.get("preco_unit_centavos") is None
                    and it_novo.preco_unit_centavos is not None
                ):
                    it_atual["preco_unit_centavos"] = it_novo.preco_unit_centavos
                if (
                    it_atual.get("valor_centavos") is None
                    and it_novo.valor_centavos is not None
                ):
                    it_atual["valor_centavos"] = it_novo.valor_centavos
        elif itens_atuais and nova.valor_centavos is not None:
            for it_atual in itens_atuais:
                if it_atual.get("preco_unit_centavos") is None:
                    it_atual["preco_unit_centavos"] = nova.valor_centavos
        atualizado["itens"] = itens_atuais

    elif tipo in {"gasto", "pagamento"}:
        if atualizado.get("valor_centavos") is None:
            if nova.valor_centavos is not None:
                atualizado["valor_centavos"] = nova.valor_centavos
            elif nova.itens and nova.itens[0].valor_centavos is not None:
                atualizado["valor_centavos"] = nova.itens[0].valor_centavos
            elif nova.itens and nova.itens[0].preco_unit_centavos is not None:
                atualizado["valor_centavos"] = nova.itens[0].preco_unit_centavos

    if not atualizado.get("parceiro_nome") and nova.parceiro_nome:
        atualizado["parceiro_nome"] = nova.parceiro_nome
    if atualizado.get("valor_pago_centavos") is None and nova.valor_pago_centavos is not None:
        atualizado["valor_pago_centavos"] = nova.valor_pago_centavos
    return atualizado


def _aplicar_texto_valores(
    raw_dict: dict[str, Any],
    texto: str,
    gemini: Any,
) -> dict[str, Any] | None:
    """Tenta preencher valores faltantes a partir de uma resposta curta ou via LLM."""
    atualizado = dict(raw_dict)
    tipo = str(atualizado.get("tipo") or "")
    itens = [dict(it) for it in (atualizado.get("itens") or [])]

    if tipo in {"compra", "venda"} and itens:
        falta_qtd = any(it.get("quantidade") is None for it in itens)
        falta_preco = any(it.get("preco_unit_centavos") is None for it in itens)
        if not falta_qtd and falta_preco:
            centavos = parse_brl_para_centavos(texto)
            if centavos is not None and centavos >= 0:
                eh_total = "total" in texto.lower()
                for it in itens:
                    if it.get("preco_unit_centavos") is None:
                        qtd = int(it["quantidade"])
                        it["preco_unit_centavos"] = (
                            div_arred(centavos, qtd) if eh_total and qtd > 0 else centavos
                        )
                atualizado["itens"] = itens
                return atualizado

    if tipo in {"gasto", "pagamento"} and atualizado.get("valor_centavos") is None:
        centavos = parse_brl_para_centavos(texto)
        if centavos is not None and centavos >= 0:
            atualizado["valor_centavos"] = centavos
            return atualizado

    if tipo == "perda":
        limpo = texto.strip()
        if limpo.isdigit() and int(limpo) > 0:
            atualizado["itens"] = [
                {
                    "produto": itens[0].get("produto") if itens else None,
                    "quantidade": int(limpo),
                    "preco_unit_centavos": None,
                    "valor_centavos": None,
                }
            ]
            return atualizado

    try:
        nova_extracao = gemini.extract_from_text(texto)
    except ExtractionValidationError:
        return None
    return _mesclar_extracao_valores(atualizado, nova_extracao)


def _cadastrar_parceiro(
    repo: Any,
    owner_id: str,
    tipo_parceiro: str,
    nome: str,
) -> Parceiro:
    nome_limpo = " ".join(nome.split()).strip()
    nome_norm = normalizar_nome(nome_limpo)
    doc_id = build_appwrite_id(f"parceiro_{owner_id}_{tipo_parceiro}_{nome_norm}")
    repo.create_record_idempotent(
        "parceiro",
        doc_id,
        {
            "owner_id": owner_id,
            "tipo": tipo_parceiro,
            "nome": nome_limpo,
            "nome_normalizado": nome_norm,
            "apelidos": [],
        },
    )
    return Parceiro(
        id=doc_id,
        owner_id=owner_id,
        tipo=tipo_parceiro,
        nome=nome_limpo,
        nome_normalizado=nome_norm,
    )


def _calcular_metricas_repo(
    repo: Any,
    owner_id: str,
    *,
    viagem_id: str | None = None,
    created_after: str | None = None,
) -> MetricasViagem:
    compras = [
        _to_compra(r)
        for r in repo.list_lancamentos(
            "compra",
            owner_id,
            viagem_id=viagem_id,
            status=CONFIRMADO,
            created_after=created_after,
        )
    ]
    vendas = [
        _to_venda(r)
        for r in repo.list_lancamentos(
            "venda",
            owner_id,
            viagem_id=viagem_id,
            status=CONFIRMADO,
            created_after=created_after,
        )
    ]
    gastos = [
        _to_gasto(r)
        for r in repo.list_lancamentos(
            "gasto",
            owner_id,
            viagem_id=viagem_id,
            status=CONFIRMADO,
            created_after=created_after,
        )
    ]
    perdas = [
        _to_perda(r)
        for r in repo.list_lancamentos(
            "perda",
            owner_id,
            viagem_id=viagem_id,
            status=CONFIRMADO,
            created_after=created_after,
        )
    ]
    return calcular_metricas_viagem(
        compras, vendas, gastos, perdas, viagem_id=viagem_id
    )


def _formatar_card_viagem(viagem: dict[str, Any], metricas: MetricasViagem) -> str:
    origem = viagem.get("origem") or "Viagem"
    data_v = (viagem.get("data") or "").strip()
    produto = (viagem.get("produto") or "").strip()
    unidade = normalizar_unidade(viagem.get("unidade")) or "un"
    resumo = metricas.resumo

    linhas: list[str] = [f"📊 *Resumo da viagem ({origem})*"]
    meta_parts: list[str] = []
    if data_v:
        meta_parts.append(f"📅 {data_v}")
    if produto:
        meta_parts.append(f"🏷️ *{produto}*")
    if meta_parts:
        linhas.append(" • ".join(meta_parts))
    linhas.append("")

    if metricas.qtd_comprada > 0:
        linhas.append(
            f"🛒 *Lote:* {metricas.qtd_comprada} {unidade} — "
            f"{formatar_centavos_brl(resumo.total_compras_centavos)} "
            f"_(média {formatar_centavos_brl(metricas.custo_medio_unit_centavos)}/{unidade})_"
        )
    else:
        linhas.append(
            f"🛒 *Lote:* 0 {unidade} — {formatar_centavos_brl(resumo.total_compras_centavos)}"
        )

    linhas.append(f"⛽ *Gastos:* {formatar_centavos_brl(resumo.total_gastos_centavos)}")
    linhas.append(
        f"💰 *Vendido:* {metricas.qtd_vendida} {unidade} — "
        f"{formatar_centavos_brl(resumo.total_vendas_centavos)} "
        f"_(recebido {formatar_centavos_brl(metricas.total_recebido_vendas_centavos)} | "
        f"fiado {formatar_centavos_brl(metricas.total_fiado_vendas_centavos)})_"
    )
    if metricas.qtd_perdida > 0:
        linhas.append(f"📉 *Perdas:* {metricas.qtd_perdida} {unidade}")

    if resumo.estoque > 0 and metricas.valor_estoque_custo_centavos > 0:
        linhas.append(
            f"📦 *Estoque:* *{resumo.estoque} {unidade}* "
            f"_(custo {formatar_centavos_brl(metricas.valor_estoque_custo_centavos)})_"
        )
    else:
        linhas.append(f"📦 *Estoque:* *{resumo.estoque} {unidade}*")

    if resumo.estoque > 0:
        linhas.append(
            f"📈 *Caixa parcial:* {formatar_centavos_brl(resumo.lucro_centavos)}"
        )
    else:
        linhas.append(
            f"📈 *Lucro líquido:* {formatar_centavos_brl(resumo.lucro_centavos)}"
        )

    if (
        metricas.preco_empate_restante_centavos is not None
        and metricas.preco_empate_restante_centavos > 0
    ):
        linhas.append(
            f"↳ _empata vendendo o restante a "
            f"{formatar_centavos_brl(metricas.preco_empate_restante_centavos)}/{unidade}_"
        )

    return "\n".join(linhas)


def _responder_resumo(
    repo: Any, owner_id: str, *, now_iso: str | None = None
) -> str:
    todas_vendas = [
        _to_venda(r)
        for r in repo.list_lancamentos("venda", owner_id, status=CONFIRMADO)
    ]
    todos_pagamentos = [
        _to_pagamento(r)
        for r in repo.list_lancamentos("pagamento", owner_id, status=CONFIRMADO)
    ]
    fiado_geral = calcular_fiado(todas_vendas, todos_pagamentos)
    linha_fiado = (
        f"\n💳 *Fiado total em aberto:* "
        f"{formatar_centavos_brl(fiado_geral.total_em_aberto_centavos)}"
        if fiado_geral.total_em_aberto_centavos > 0
        else ""
    )

    viagem = repo.get_viagem_aberta(owner_id)
    if viagem is not None and viagem.get("$id"):
        viagem_id = str(viagem["$id"])
        metricas = _calcular_metricas_repo(repo, owner_id, viagem_id=viagem_id)
        return _formatar_card_viagem(viagem, metricas) + linha_fiado

    agora_utc = _parse_now_utc(now_iso) if now_iso else datetime.now(timezone.utc)
    inicio_dia_utc = _inicio_dia_brt_em_utc_iso(agora_utc)
    metricas = _calcular_metricas_repo(
        repo, owner_id, viagem_id=None, created_after=inicio_dia_utc
    )
    resumo = metricas.resumo
    return (
        "ℹ️ Nenhuma viagem aberta no momento.\n\n"
        "📊 *Resumo de hoje*\n"
        f"💰 *Vendas:* {formatar_centavos_brl(resumo.total_vendas_centavos)}\n"
        f"🛒 *Compras:* {formatar_centavos_brl(resumo.total_compras_centavos)}\n"
        f"⛽ *Gastos:* {formatar_centavos_brl(resumo.total_gastos_centavos)}\n"
        f"📈 *Lucro:* {formatar_centavos_brl(resumo.lucro_centavos)}\n"
        f"📦 *Estoque:* *{resumo.estoque} un*"
        f"{linha_fiado}"
    )


def _responder_fiado(
    repo: Any, owner_id: str, nome_cliente: str | None = None
) -> str:
    vendas = [
        _to_venda(r)
        for r in repo.list_lancamentos("venda", owner_id, status=CONFIRMADO)
    ]
    pagamentos = [
        _to_pagamento(r)
        for r in repo.list_lancamentos("pagamento", owner_id, status=CONFIRMADO)
    ]
    parceiros = [_row_to_parceiro(r) for r in repo.list_parceiros(owner_id)]
    nomes_por_id = {p.id: p.nome for p in parceiros if p.id}

    if nome_cliente is not None:
        resultado = encontrar_parceiro(nome_cliente, parceiros, tipo=TIPO_CLIENTE)
        if resultado.ambiguo:
            nomes = ", ".join(p.nome for p, _ in resultado.candidatos[:3])
            return (
                f"👥 Encontrei mais de um cliente parecido (*{nomes}*). "
                "_Informe o nome mais completo após_ `fiado`."
            )
        if resultado.parceiro is None or not resultado.parceiro.id:
            return (
                f"🔎 Não encontrei o cliente *{nome_cliente}* no cadastro."
            )
        parceiro = resultado.parceiro
        fiado_cli = calcular_fiado(vendas, pagamentos, parceiro_id=parceiro.id)
        det = fiado_cli.por_cliente.get(parceiro.id)
        if det is None:
            return (
                f"💳 *Fiado — {parceiro.nome}*\n"
                "• Vendido: R$ 0,00\n"
                "• Pago na entrega: R$ 0,00\n"
                "• Pagamentos recebidos: R$ 0,00\n"
                "✅ *Saldo devedor:* *R$ 0,00*"
            )
        linhas = [
            f"💳 *Fiado — {parceiro.nome}*",
            f"• Vendido: {formatar_centavos_brl(det.total_vendido_centavos)}",
            f"• Pago na entrega: {formatar_centavos_brl(det.total_pago_na_venda_centavos)}",
            f"• Pagamentos recebidos: {formatar_centavos_brl(det.total_pagamentos_centavos)}",
        ]
        if det.saldo_devedor_centavos > 0:
            linhas.append(
                f"📌 *Saldo devedor:* *{formatar_centavos_brl(det.saldo_devedor_centavos)}*"
            )
        elif det.credito_centavos > 0:
            linhas.append(
                f"💚 *Crédito:* *{formatar_centavos_brl(det.credito_centavos)}*"
            )
        else:
            linhas.append("✅ *Saldo devedor:* *R$ 0,00* _(conta quitada)_")
        return "\n".join(linhas)

    fiado_geral = calcular_fiado(vendas, pagamentos)
    if fiado_geral.total_em_aberto_centavos == 0:
        return "✅ *Fiado zerado!* Nenhum cliente com saldo em aberto."

    devedores = sorted(
        (
            c
            for c in fiado_geral.por_cliente.values()
            if c.saldo_devedor_centavos > 0
        ),
        key=lambda c: (
            -c.saldo_devedor_centavos,
            nomes_por_id.get(c.parceiro_id, c.parceiro_id),
        ),
    )
    linhas = ["💳 *Fiado em aberto*"]
    for item in devedores:
        nome = nomes_por_id.get(item.parceiro_id) or item.parceiro_id
        linhas.append(
            f"• *{nome}:* {formatar_centavos_brl(item.saldo_devedor_centavos)}"
        )
    linhas.append("")
    linhas.append(
        f"💳 *Total em aberto:* *{formatar_centavos_brl(fiado_geral.total_em_aberto_centavos)}*"
    )
    return "\n".join(linhas)


def _responder_lista_hoje(
    repo: Any, owner_id: str, *, now_iso: str | None = None
) -> str:
    agora_utc = _parse_now_utc(now_iso) if now_iso else datetime.now(timezone.utc)
    itens = listar_lancamentos_do_dia(repo, owner_id, now_utc=agora_utc)
    if not itens:
        return "ℹ️ Nenhum lançamento confirmado hoje até o momento."

    linhas = ["📋 *Lançamentos de hoje*"]
    for item in itens:
        linhas.append(f"{item.indice}. {item.resumo_linha}")
    linhas.append("")
    linhas.append(
        "_Para cancelar um item, mande_ `desfaz N` _ou_ `desfaz <termo>`."
    )
    return "\n".join(linhas)


def _cancelar_item_e_raw_associado(
    repo: Any, owner_id: str, item: ItemDia
) -> None:
    repo.update_record(item.tabela, item.doc_id, {"status": CANCELADO})
    ref_alvo = f"{item.tabela}:{item.doc_id}"
    try:
        raws = repo.list_lancamentos("lancamento_raw", owner_id, status=CONFIRMADO)
    except Exception:
        return
    for raw in raws:
        refs = raw.get("referencia_ids") or []
        if ref_alvo in refs:
            raw_id = str(raw.get("$id") or "")
            if raw_id and all(
                (
                    repo.get_record(r.split(":", 1)[0], r.split(":", 1)[1]) or {}
                ).get("status")
                == CANCELADO
                for r in refs
                if isinstance(r, str) and ":" in r
            ):
                repo.update_record("lancamento_raw", raw_id, {"status": CANCELADO})


def _desfazer_por_alvo(
    repo: Any,
    evolution: Any,
    *,
    owner_id: str,
    indice: int | None,
    termo: str | None,
    now_iso: str,
) -> dict[str, Any]:
    agora_utc = _parse_now_utc(now_iso)
    itens = listar_lancamentos_do_dia(repo, owner_id, now_utc=agora_utc)

    if indice is not None:
        alvo = next((item for item in itens if item.indice == indice), None)
        if alvo is None:
            msg = (
                f"ℹ️ Não encontrei o item #{indice} nos lançamentos de hoje. "
                "Mande `hoje` para ver a lista numerada."
            )
            evolution.send_text(owner_id, msg)
            return {
                "ok": True,
                "action": "target_not_found",
                "indice": indice,
                "message": msg,
            }
        _cancelar_item_e_raw_associado(repo, owner_id, alvo)
        msg = f"↩️ *Desfeito (#{indice})!* {alvo.resumo_linha} cancelado."
        evolution.send_text(owner_id, msg)
        return {
            "ok": True,
            "action": "cancelled_target",
            "tabela": alvo.tabela,
            "doc_id": alvo.doc_id,
            "indice": indice,
            "message": msg,
        }

    termo_exib = (termo or "").strip()
    termo_norm = normalizar_nome(termo_exib)
    alvo_termo: ItemDia | None = None
    if termo_norm:
        for item in reversed(itens):
            if termo_norm in item.texto_busca or (
                len(termo_norm) >= 3
                and fuzz.partial_ratio(termo_norm, item.texto_busca) >= 85
            ):
                alvo_termo = item
                break

    if alvo_termo is None:
        msg = (
            f"ℹ️ Não encontrei lançamento de hoje com *{termo_exib}*. "
            "Mande `hoje` para ver a lista numerada."
        )
        evolution.send_text(owner_id, msg)
        return {
            "ok": True,
            "action": "target_not_found",
            "termo": termo_exib,
            "message": msg,
        }

    _cancelar_item_e_raw_associado(repo, owner_id, alvo_termo)
    msg = f"↩️ *Desfeito!* {alvo_termo.resumo_linha} cancelado."
    evolution.send_text(owner_id, msg)
    return {
        "ok": True,
        "action": "cancelled_target",
        "tabela": alvo_termo.tabela,
        "doc_id": alvo_termo.doc_id,
        "indice": alvo_termo.indice,
        "message": msg,
    }


def _verificar_estoque_zerado(
    repo: Any, owner_id: str, viagem_id: str | None
) -> bool:
    if not viagem_id:
        return False
    metricas = _calcular_metricas_repo(repo, owner_id, viagem_id=viagem_id)
    return metricas.qtd_comprada > 0 and metricas.resumo.estoque <= 0


def _atualizar_produto_unidade_viagem(
    repo: Any,
    viagem: dict[str, Any] | None,
    extracao: ExtracaoResultado,
) -> dict[str, Any] | None:
    if viagem is None or not viagem.get("$id") or extracao.tipo != "compra":
        return viagem
    viagem_id = str(viagem["$id"])
    updates: dict[str, Any] = {}
    novo_produto = _extrair_produto_principal(extracao)
    nova_unidade = normalizar_unidade(extracao.unidade)
    if not (viagem.get("produto") or "").strip() and novo_produto:
        updates["produto"] = novo_produto
    if not normalizar_unidade(viagem.get("unidade")) and nova_unidade:
        updates["unidade"] = nova_unidade
    if updates:
        return repo.update_record("viagem", viagem_id, updates)
    return viagem


def _criar_viagem(
    repo: Any,
    *,
    owner_id: str,
    mensagem_id: str,
    origem: str,
    now_iso: str,
    produto: str | None = None,
    unidade: str | None = None,
) -> dict[str, Any]:
    viagem_id = build_appwrite_id(f"viagem_{owner_id}_{mensagem_id}")
    return repo.create_record_idempotent(
        "viagem",
        viagem_id,
        {
            "owner_id": owner_id,
            "data": _data_brt_iso(now_iso),
            "origem": origem,
            "produto": produto,
            "unidade": normalizar_unidade(unidade),
            "status": VIAGEM_ABERTA,
        },
    )


def _persistir_pendentes(
    repo: Any,
    owner_id: str,
    mensagem_id: str,
    viagem_id: str | None,
    parceiro: Parceiro | None,
    extracao: ExtracaoResultado,
    texto_original: str | None,
    now_iso: str,
    *,
    status_inicial: str = PENDENTE,
    estado_conversa: str = ESTADO_AGUARDANDO,
    extra_raw_json: dict[str, Any] | None = None,
) -> tuple[str, list[str]]:
    referencia_ids: list[str] = []
    parceiro_id = (parceiro.id or "") if parceiro else ""

    if extracao.tipo == "compra":
        for idx, item in enumerate(extracao.itens):
            ent = Compra(
                owner_id=owner_id,
                viagem_id=viagem_id or "",
                parceiro_id=parceiro_id,
                quantidade=item.quantidade,  # type: ignore[arg-type]
                preco_unit_centavos=item.preco_unit_centavos,  # type: ignore[arg-type]
                status=status_inicial,
            )
            doc_id = build_appwrite_id(f"compra_{mensagem_id}_{idx}")
            repo.create_record_idempotent(
                "compra",
                doc_id,
                {
                    "owner_id": ent.owner_id,
                    "viagem_id": ent.viagem_id,
                    "parceiro_id": ent.parceiro_id,
                    "quantidade": ent.quantidade,
                    "preco_unit_centavos": ent.preco_unit_centavos,
                    "origem": ent.origem,
                    "status": ent.status,
                },
            )
            referencia_ids.append(f"compra:{doc_id}")

    elif extracao.tipo == "venda":
        for idx, item in enumerate(extracao.itens):
            pago = (extracao.valor_pago_centavos or 0) if idx == 0 else 0
            ent = Venda(
                owner_id=owner_id,
                viagem_id=viagem_id or "",
                parceiro_id=parceiro_id,
                quantidade=item.quantidade,  # type: ignore[arg-type]
                preco_unit_centavos=item.preco_unit_centavos,  # type: ignore[arg-type]
                valor_pago_centavos=pago,
                vencimento=extracao.vencimento,
                status=status_inicial,
            )
            doc_id = build_appwrite_id(f"venda_{mensagem_id}_{idx}")
            repo.create_record_idempotent(
                "venda",
                doc_id,
                {
                    "owner_id": ent.owner_id,
                    "viagem_id": ent.viagem_id,
                    "parceiro_id": ent.parceiro_id,
                    "quantidade": ent.quantidade,
                    "preco_unit_centavos": ent.preco_unit_centavos,
                    "valor_pago_centavos": ent.valor_pago_centavos,
                    "vencimento": ent.vencimento,
                    "status": ent.status,
                },
            )
            referencia_ids.append(f"venda:{doc_id}")

    elif extracao.tipo == "gasto":
        valores = (
            [extracao.valor_centavos]
            if extracao.valor_centavos is not None
            else [item.valor_centavos for item in extracao.itens]
        )
        categoria = extracao.categoria or "outros"
        for idx, val in enumerate(valores):
            ent = Gasto(
                owner_id=owner_id,
                viagem_id=viagem_id or "",
                categoria=categoria,
                valor_centavos=val,  # type: ignore[arg-type]
                status=status_inicial,
            )
            doc_id = build_appwrite_id(f"gasto_{mensagem_id}_{idx}")
            repo.create_record_idempotent(
                "gasto",
                doc_id,
                {
                    "owner_id": ent.owner_id,
                    "viagem_id": viagem_id,
                    "categoria": ent.categoria,
                    "valor_centavos": ent.valor_centavos,
                    "comprovante_file_id": ent.comprovante_file_id,
                    "status": ent.status,
                },
            )
            referencia_ids.append(f"gasto:{doc_id}")

    elif extracao.tipo == "perda":
        motivo = extracao.motivo or ""
        for idx, item in enumerate(extracao.itens):
            ent = Perda(
                owner_id=owner_id,
                viagem_id=viagem_id or "",
                quantidade=item.quantidade,  # type: ignore[arg-type]
                motivo=motivo,
                status=status_inicial,
            )
            doc_id = build_appwrite_id(f"perda_{mensagem_id}_{idx}")
            repo.create_record_idempotent(
                "perda",
                doc_id,
                {
                    "owner_id": ent.owner_id,
                    "viagem_id": ent.viagem_id,
                    "quantidade": ent.quantidade,
                    "motivo": ent.motivo,
                    "origem": ent.origem,
                    "valor_centavos": ent.valor_centavos,
                    "status": ent.status,
                },
            )
            referencia_ids.append(f"perda:{doc_id}")

    elif extracao.tipo == "pagamento":
        valores = (
            [extracao.valor_centavos]
            if extracao.valor_centavos is not None
            else [item.valor_centavos for item in extracao.itens]
        )
        data_hoje = _data_brt_iso(now_iso)
        parceiro_id_pag = parceiro.id if parceiro and parceiro.id else None
        for idx, val in enumerate(valores):
            ent = Pagamento(
                owner_id=owner_id,
                venda_id="",
                valor_centavos=val,  # type: ignore[arg-type]
                data=data_hoje,
                origem=ORIGEM_MANUAL,
                parceiro_id=parceiro_id_pag,
                status=status_inicial,
            )
            doc_id = build_appwrite_id(f"pagamento_{mensagem_id}_{idx}")
            repo.create_record_idempotent(
                "pagamento",
                doc_id,
                {
                    "owner_id": ent.owner_id,
                    "venda_id": ent.venda_id,
                    "parceiro_id": ent.parceiro_id,
                    "valor_centavos": ent.valor_centavos,
                    "data": ent.data,
                    "origem": ent.origem,
                    "status": ent.status,
                },
            )
            referencia_ids.append(f"pagamento:{doc_id}")

    raw_payload = _extracao_to_dict(extracao)
    if extra_raw_json:
        raw_payload.update(extra_raw_json)

    lanc_raw_id = build_appwrite_id(f"raw_{mensagem_id}")
    repo.create_record_idempotent(
        "lancamento_raw",
        lanc_raw_id,
        {
            "owner_id": owner_id,
            "mensagem_id": mensagem_id,
            "transcricao": extracao.transcricao or texto_original or "",
            "json_llm": json.dumps(raw_payload, ensure_ascii=False),
            "status": status_inicial,
            "referencia_ids": referencia_ids,
        },
    )
    repo.upsert_conversa(
        owner_id=owner_id,
        estado=estado_conversa,
        ultimo_lancamento_raw_id=lanc_raw_id,
        atualizado_em=now_iso,
    )
    return lanc_raw_id, referencia_ids


def _finalizar_lancamento(
    repo: Any,
    evolution: Any,
    *,
    owner_id: str,
    mensagem_id: str,
    parceiro: Parceiro | None,
    extracao: ExtracaoResultado,
    texto_original: str | None,
    now_iso: str,
    viagem: dict[str, Any] | None = None,
    gasto_geral: bool = False,
    viagem_auto_id: str | None = None,
    viagem_auto_origem: str | None = None,
    prefixo_msg: str | None = None,
) -> dict[str, Any]:
    if gasto_geral:
        viagem_id: str | None = None
    elif viagem is not None and viagem.get("$id"):
        viagem_id = str(viagem["$id"])
    else:
        viagem = repo.get_viagem_aberta(owner_id)
        viagem_id = str(viagem["$id"]) if viagem and viagem.get("$id") else None

    motivo_alerta = _verificar_valor_fora_padrao(repo, owner_id, viagem_id, extracao)
    auto_confirmar = motivo_alerta is None
    status_inicial = CONFIRMADO if auto_confirmar else PENDENTE
    estado_conversa = ESTADO_OCIOSA if auto_confirmar else ESTADO_AGUARDANDO

    extra_raw: dict[str, Any] = {}
    if viagem_auto_id:
        extra_raw["_viagem_auto_id"] = viagem_auto_id

    lanc_raw_id, referencia_ids = _persistir_pendentes(
        repo=repo,
        owner_id=owner_id,
        mensagem_id=mensagem_id,
        viagem_id=viagem_id,
        parceiro=parceiro,
        extracao=extracao,
        texto_original=texto_original,
        now_iso=now_iso,
        status_inicial=status_inicial,
        estado_conversa=estado_conversa,
        extra_raw_json=extra_raw or None,
    )

    if auto_confirmar and extracao.tipo == "compra" and viagem is not None:
        viagem = _atualizar_produto_unidade_viagem(repo, viagem, extracao)

    nota_saldo_pagamento: str | None = None
    if auto_confirmar and extracao.tipo == "pagamento" and parceiro and parceiro.id:
        vendas_cli = [
            _to_venda(r)
            for r in repo.list_lancamentos("venda", owner_id, status=CONFIRMADO)
        ]
        pags_cli = [
            _to_pagamento(r)
            for r in repo.list_lancamentos("pagamento", owner_id, status=CONFIRMADO)
        ]
        fiado_cli = calcular_fiado(vendas_cli, pags_cli, parceiro_id=parceiro.id)
        det_cli = fiado_cli.por_cliente.get(parceiro.id)
        saldo_restante = det_cli.saldo_devedor_centavos if det_cli else 0
        if saldo_restante > 0:
            nota_saldo_pagamento = (
                f"(_saldo restante: {formatar_centavos_brl(saldo_restante)}_)"
            )
        else:
            nota_saldo_pagamento = "(_conta quitada!_)"

    unidade_exib = (
        normalizar_unidade(viagem.get("unidade") if viagem else None)
        or normalizar_unidade(extracao.unidade)
        or None
    )
    nome_exibicao = parceiro.nome if parceiro else extracao.parceiro_nome
    mensagem = _formatar_confirmacao_uma_linha(
        extracao,
        nome_exibicao,
        auto_confirmado=auto_confirmar,
        motivo_alerta=motivo_alerta,
        gasto_geral=gasto_geral,
        unidade=unidade_exib,
        viagem_auto_origem=viagem_auto_origem,
        nota_saldo=nota_saldo_pagamento,
    )
    if prefixo_msg:
        mensagem = f"{prefixo_msg} {mensagem}"

    if (
        auto_confirmar
        and extracao.tipo in {"venda", "perda"}
        and _verificar_estoque_zerado(repo, owner_id, viagem_id)
    ):
        mensagem = (
            f"{mensagem}\n"
            "_Estoque zerado! Mande `encerrar viagem` quando quiser fechar._"
        )

    evolution.send_text(owner_id, mensagem)

    return {
        "ok": True,
        "action": "confirmed_auto" if auto_confirmar else "pending_created",
        "lancamento_raw_id": lanc_raw_id,
        "referencia_ids": referencia_ids,
        "message": mensagem,
    }


def _processar_lancamento_com_parceiro(
    repo: Any,
    evolution: Any,
    *,
    owner_id: str,
    mensagem_id: str,
    parceiro: Parceiro | None,
    extracao: ExtracaoResultado,
    texto_original: str | None,
    now_iso: str,
) -> dict[str, Any]:
    tipo = extracao.tipo

    if tipo == "pagamento":
        return _finalizar_lancamento(
            repo,
            evolution,
            owner_id=owner_id,
            mensagem_id=mensagem_id,
            parceiro=parceiro,
            extracao=extracao,
            texto_original=texto_original,
            now_iso=now_iso,
        )

    if tipo == "gasto":
        cat_norm = normalizar_nome(extracao.categoria or "")
        if cat_norm in _CATEGORIAS_GERAIS:
            return _finalizar_lancamento(
                repo,
                evolution,
                owner_id=owner_id,
                mensagem_id=mensagem_id,
                parceiro=None,
                extracao=extracao,
                texto_original=texto_original,
                now_iso=now_iso,
                gasto_geral=True,
            )
        viagem = repo.get_viagem_aberta(owner_id)
        if viagem is None:
            valores = [
                i.valor_centavos for i in extracao.itens if i.valor_centavos is not None
            ]
            total = (
                extracao.valor_centavos
                if extracao.valor_centavos is not None
                else sum(valores)
            )
            cat = extracao.categoria or "outros"
            rascunho = {
                "_acao": "gasto_sem_viagem",
                "extracao": _extracao_to_dict(extracao),
            }
            lanc_raw_id = _salvar_rascunho_generico(
                repo=repo,
                owner_id=owner_id,
                mensagem_id=mensagem_id,
                payload=rascunho,
                transcricao=extracao.transcricao or texto_original or "",
                now_iso=now_iso,
            )
            pergunta = (
                f"⚠️ Não há viagem aberta para registrar este gasto "
                f"(*{cat}* — {formatar_centavos_brl(total)}).\n"
                "Responda:\n"
                "• `1` (ou o nome do destino) para abrir uma nova viagem\n"
                "• `2` (ou `geral`) para lançar como gasto geral\n"
                "• `desfaz` para cancelar"
            )
            evolution.send_text(owner_id, pergunta)
            return {
                "ok": True,
                "action": "asked_trip_for_expense",
                "lancamento_raw_id": lanc_raw_id,
                "message": pergunta,
            }
        return _finalizar_lancamento(
            repo,
            evolution,
            owner_id=owner_id,
            mensagem_id=mensagem_id,
            parceiro=None,
            extracao=extracao,
            texto_original=texto_original,
            now_iso=now_iso,
            viagem=viagem,
        )

    if tipo in {"venda", "perda"}:
        viagem = repo.get_viagem_aberta(owner_id)
        if viagem is None:
            evolution.send_text(owner_id, _MSG_SEM_VIAGEM_ESTOQUE)
            return {
                "ok": True,
                "action": "no_open_trip",
                "message": _MSG_SEM_VIAGEM_ESTOQUE,
            }
        return _finalizar_lancamento(
            repo,
            evolution,
            owner_id=owner_id,
            mensagem_id=mensagem_id,
            parceiro=parceiro,
            extracao=extracao,
            texto_original=texto_original,
            now_iso=now_iso,
            viagem=viagem,
        )

    # tipo == "compra"
    viagem = repo.get_viagem_aberta(owner_id)
    novo_produto = _extrair_produto_principal(extracao)
    nova_unidade = normalizar_unidade(extracao.unidade)

    if viagem is None:
        origem_auto = _origem_padrao_brt(now_iso)
        viagem_auto = _criar_viagem(
            repo,
            owner_id=owner_id,
            mensagem_id=mensagem_id,
            origem=origem_auto,
            now_iso=now_iso,
            produto=novo_produto,
            unidade=nova_unidade,
        )
        return _finalizar_lancamento(
            repo,
            evolution,
            owner_id=owner_id,
            mensagem_id=mensagem_id,
            parceiro=parceiro,
            extracao=extracao,
            texto_original=texto_original,
            now_iso=now_iso,
            viagem=viagem_auto,
            viagem_auto_id=str(viagem_auto["$id"]),
            viagem_auto_origem=origem_auto,
        )

    produto_atual = (viagem.get("produto") or "").strip()
    if produto_atual and novo_produto and not produtos_sao_compativeis(
        produto_atual, novo_produto
    ):
        viagem_id = str(viagem["$id"])
        metricas_atual = _calcular_metricas_repo(repo, owner_id, viagem_id=viagem_id)
        qtd_sobra = max(0, metricas_atual.resumo.estoque)
        unidade_atual = (viagem.get("unidade") or "").strip() or "un"
        rascunho = {
            "_acao": "produto_diferente",
            "viagem_atual_id": viagem_id,
            "extracao": _extracao_to_dict(extracao),
            "novo_produto": novo_produto,
            "parceiro_id": (parceiro.id or "") if parceiro else "",
            "parceiro_nome": (
                parceiro.nome if parceiro else (extracao.parceiro_nome or "")
            ),
            "qtd_sobra": qtd_sobra,
            "unidade_atual": unidade_atual,
        }
        lanc_raw_id = _salvar_rascunho_generico(
            repo=repo,
            owner_id=owner_id,
            mensagem_id=mensagem_id,
            payload=rascunho,
            transcricao=extracao.transcricao or texto_original or "",
            now_iso=now_iso,
        )
        origem_atual = viagem.get("origem") or "atual"
        if qtd_sobra > 0:
            pergunta = (
                f"🔄 A viagem aberta (*{origem_atual}*) é de *{produto_atual}* "
                f"(restam *{qtd_sobra} {unidade_atual}* em estoque — não transferíveis para *{novo_produto}*), "
                f"e esta compra é de *{novo_produto}*.\n"
                f"Responda *1* (ou `sim`) para *encerrar mantendo alerta da sobra* e abrir nova viagem de *{novo_produto}*, "
                f"*2* (ou `perda`) para *baixar a sobra como perda* e abrir nova viagem, "
                f"ou `desfaz` para cancelar."
            )
        else:
            pergunta = (
                f"🔄 A viagem aberta (*{origem_atual}*) é de *{produto_atual}*, "
                f"e esta compra é de *{novo_produto}*.\n"
                f"_Quer encerrar a viagem atual e abrir uma nova viagem de {novo_produto}? "
                f"Responda_ `sim` _ou_ `desfaz`."
            )
        evolution.send_text(owner_id, pergunta)
        return {
            "ok": True,
            "action": "asked_product_switch",
            "lancamento_raw_id": lanc_raw_id,
            "message": pergunta,
        }

    return _finalizar_lancamento(
        repo,
        evolution,
        owner_id=owner_id,
        mensagem_id=mensagem_id,
        parceiro=parceiro,
        extracao=extracao,
        texto_original=texto_original,
        now_iso=now_iso,
        viagem=viagem,
    )


def _processar_abrir_viagem(
    repo: Any,
    evolution: Any,
    *,
    owner_id: str,
    mensagem_id: str,
    origem: str | None,
    now_iso: str,
) -> dict[str, Any]:
    nova_origem = (origem or "").strip() or _origem_padrao_brt(now_iso)
    viagem_atual = repo.get_viagem_aberta(owner_id)

    if viagem_atual is None:
        viagem = _criar_viagem(
            repo,
            owner_id=owner_id,
            mensagem_id=mensagem_id,
            origem=nova_origem,
            now_iso=now_iso,
            produto=None,
            unidade=None,
        )
        msg = (
            f"🚚 *Viagem aberta!* *{nova_origem}* ({viagem['data']}).\n"
            "_Pode enviar suas compras, vendas e gastos por áudio ou texto._"
        )
        evolution.send_text(owner_id, msg)
        return {
            "ok": True,
            "action": "trip_opened",
            "viagem_id": str(viagem["$id"]),
            "message": msg,
        }

    viagem_atual_id = str(viagem_atual["$id"])
    compras_atual = [
        _to_compra(r)
        for r in repo.list_lancamentos(
            "compra", owner_id, viagem_id=viagem_atual_id, status=CONFIRMADO
        )
    ]
    vendas_atual = [
        _to_venda(r)
        for r in repo.list_lancamentos(
            "venda", owner_id, viagem_id=viagem_atual_id, status=CONFIRMADO
        )
    ]
    gastos_atual = [
        _to_gasto(r)
        for r in repo.list_lancamentos(
            "gasto", owner_id, viagem_id=viagem_atual_id, status=CONFIRMADO
        )
    ]
    perdas_atual = [
        _to_perda(r)
        for r in repo.list_lancamentos(
            "perda", owner_id, viagem_id=viagem_atual_id, status=CONFIRMADO
        )
    ]
    metricas = calcular_metricas_viagem(
        compras_atual,
        vendas_atual,
        gastos_atual,
        perdas_atual,
        viagem_id=viagem_atual_id,
    )
    card = _formatar_card_viagem(viagem_atual, metricas)
    produto_origem = (viagem_atual.get("produto") or "").strip() or None
    unidade_origem = (viagem_atual.get("unidade") or "").strip() or None
    transf = calcular_transferencia_sobra(
        compras_atual,
        vendas_atual,
        perdas_atual,
        viagem_id=viagem_atual_id,
        produto_origem=produto_origem,
        produto_destino=None,
    )

    rascunho: dict[str, Any] = {
        "_acao": "encerrar_e_abrir",
        "viagem_atual_id": viagem_atual_id,
        "nova_origem": nova_origem,
    }
    if transf.qtd_sobra > 0:
        rascunho.update(
            {
                "qtd_sobra": transf.qtd_sobra,
                "custo_medio_unit_centavos": transf.custo_medio_unit_centavos,
                "custo_sobra_centavos": transf.custo_sobra_centavos,
                "produto_origem": produto_origem,
                "unidade_origem": unidade_origem,
            }
        )
        un = unidade_origem or "un"
        custo_sobra_brl = formatar_centavos_brl(transf.custo_sobra_centavos)
        msg = (
            f"⚠️ Já existe uma viagem aberta.\n\n"
            f"{card}\n\n"
            f"📦 Restam *{transf.qtd_sobra} {un}* (custo *{custo_sobra_brl}*).\n"
            f"Responda *1* (ou `sim`) para *transferir para {nova_origem}*, "
            f"*2* para *lançar como perda*, *3* para *encerrar mantendo alerta* "
            f"ou `desfaz` para cancelar."
        )
    else:
        msg = (
            f"⚠️ Já existe uma viagem aberta.\n\n"
            f"{card}\n\n"
            f"_Quer encerrar esta viagem e abrir *{nova_origem}*? Responda_ `sim` _ou_ `desfaz`."
        )

    lanc_raw_id = _salvar_rascunho_generico(
        repo=repo,
        owner_id=owner_id,
        mensagem_id=mensagem_id,
        payload=rascunho,
        transcricao=f"abrir viagem {nova_origem}",
        now_iso=now_iso,
    )
    evolution.send_text(owner_id, msg)
    return {
        "ok": True,
        "action": "asked_close_and_open",
        "lancamento_raw_id": lanc_raw_id,
        "message": msg,
    }


def _processar_encerrar_viagem(
    repo: Any,
    evolution: Any,
    *,
    owner_id: str,
    mensagem_id: str,
    now_iso: str,
) -> dict[str, Any]:
    viagem = repo.get_viagem_aberta(owner_id)
    if viagem is None:
        msg = "ℹ️ Não há nenhuma viagem aberta no momento."
        evolution.send_text(owner_id, msg)
        return {"ok": True, "action": "no_open_trip", "message": msg}

    viagem_id = str(viagem["$id"])
    unidade = normalizar_unidade(viagem.get("unidade")) or "un"
    metricas = _calcular_metricas_repo(repo, owner_id, viagem_id=viagem_id)
    card = _formatar_card_viagem(viagem, metricas)

    alertas: list[str] = []
    if metricas.resumo.estoque > 0:
        alertas.append(
            f"⚠️ *Estoque restante:* ainda há *{metricas.resumo.estoque} {unidade}* em estoque."
        )
    if metricas.total_fiado_vendas_centavos > 0:
        alertas.append(
            f"⚠️ *Fiado em aberto:* {formatar_centavos_brl(metricas.total_fiado_vendas_centavos)}."
        )

    bloco_alertas = ("\n" + "\n".join(alertas) + "\n") if alertas else "\n"
    msg = (
        f"🏁 *Fechamento de viagem*\n\n"
        f"{card}\n"
        f"{bloco_alertas}"
        "_Responda_ `sim` _para encerrar a viagem ou_ `desfaz` _para manter aberta._"
    )
    rascunho = {
        "_acao": "encerrar_viagem",
        "viagem_id": viagem_id,
        "origem": viagem.get("origem") or "",
    }
    lanc_raw_id = _salvar_rascunho_generico(
        repo=repo,
        owner_id=owner_id,
        mensagem_id=mensagem_id,
        payload=rascunho,
        transcricao="encerrar viagem",
        now_iso=now_iso,
    )
    evolution.send_text(owner_id, msg)
    return {
        "ok": True,
        "action": "asked_close_trip",
        "lancamento_raw_id": lanc_raw_id,
        "message": msg,
    }


def _processar_reabrir_viagem(
    repo: Any,
    evolution: Any,
    *,
    owner_id: str,
) -> dict[str, Any]:
    viagem_aberta = repo.get_viagem_aberta(owner_id)
    if viagem_aberta is not None:
        origem_aberta = viagem_aberta.get("origem") or "atual"
        msg = (
            f"ℹ️ Já existe uma viagem aberta (*{origem_aberta}*). "
            "Encerre ela antes de reabrir outra."
        )
        evolution.send_text(owner_id, msg)
        return {
            "ok": True,
            "action": "trip_already_open",
            "viagem_id": str(viagem_aberta["$id"]),
            "message": msg,
        }

    ultima = repo.get_ultima_viagem_encerrada(owner_id)
    if ultima is None:
        msg = "ℹ️ Não encontrei nenhuma viagem encerrada para reabrir."
        evolution.send_text(owner_id, msg)
        return {"ok": True, "action": "no_closed_trip", "message": msg}

    viagem_id = str(ultima["$id"])
    repo.update_record("viagem", viagem_id, {"status": VIAGEM_ABERTA})
    origem = ultima.get("origem") or "Viagem"
    data_v = ultima.get("data") or ""
    msg = (
        f"🔓 *Viagem reaberta!* *{origem}* ({data_v}).\n"
        "_Pode continuar lançando normalmente._"
    )
    evolution.send_text(owner_id, msg)
    return {
        "ok": True,
        "action": "trip_reopened",
        "viagem_id": viagem_id,
        "message": msg,
    }


def _desfazer_ultimo_ocioso(
    repo: Any,
    evolution: Any,
    *,
    owner_id: str,
    conversa: dict[str, Any] | None,
    now_iso: str,
) -> dict[str, Any]:
    ultimo_id = str(conversa.get("ultimo_lancamento_raw_id") or "") if conversa else ""
    if ultimo_id:
        _atualizar_status_lancamento_raw(repo, ultimo_id, CANCELADO)
        repo.upsert_conversa(owner_id, ESTADO_OCIOSA, None, now_iso)
        evolution.send_text(owner_id, "↩️ *Desfeito!* Último lançamento cancelado.")
        return {
            "ok": True,
            "action": "cancelled",
            "lancamento_raw_id": ultimo_id,
        }
    evolution.send_text(owner_id, "ℹ️ Não há nenhum lançamento recente para desfazer.")
    return {"ok": True, "action": "nothing_to_cancel"}


def _executar_cancelar_aguardando(
    repo: Any,
    evolution: Any,
    *,
    owner_id: str,
    raw_id_anterior: str,
    now_iso: str,
) -> dict[str, Any]:
    _atualizar_status_lancamento_raw(repo, raw_id_anterior, CANCELADO)
    repo.upsert_conversa(owner_id, ESTADO_OCIOSA, None, now_iso)
    evolution.send_text(owner_id, "↩️ *Desfeito!* Lançamento cancelado.")
    return {
        "ok": True,
        "action": "cancelled",
        "lancamento_raw_id": raw_id_anterior,
    }


def _executar_encerrar_e_abrir(
    repo: Any,
    evolution: Any,
    *,
    owner_id: str,
    mensagem_id: str,
    raw_id_anterior: str,
    json_anterior: dict[str, Any],
    now_iso: str,
    modo: str,
) -> dict[str, Any]:
    viagem_atual_id = str(json_anterior.get("viagem_atual_id") or "")
    nova_origem = str(json_anterior.get("nova_origem") or _origem_padrao_brt(now_iso))
    qtd_sobra = int(json_anterior.get("qtd_sobra") or 0)
    custo_medio = int(json_anterior.get("custo_medio_unit_centavos") or 0)
    custo_sobra = int(json_anterior.get("custo_sobra_centavos") or 0)
    produto_origem = (json_anterior.get("produto_origem") or "").strip() or None
    unidade_origem = (json_anterior.get("unidade_origem") or "").strip() or None
    un = unidade_origem or "un"

    _atualizar_status_lancamento_raw(repo, raw_id_anterior, CONFIRMADO)

    if qtd_sobra > 0 and modo == "transferir":
        perda_transf = Perda(
            owner_id=owner_id,
            viagem_id=viagem_atual_id,
            quantidade=qtd_sobra,
            motivo=f"Transferência para {nova_origem}",
            origem=ORIGEM_LANCAMENTO_TRANSFERENCIA,
            valor_centavos=custo_sobra,
            status=CONFIRMADO,
        )
        perda_doc_id = build_appwrite_id(f"perda_transf_{mensagem_id}")
        repo.create_record_idempotent(
            "perda",
            perda_doc_id,
            {
                "owner_id": perda_transf.owner_id,
                "viagem_id": perda_transf.viagem_id,
                "quantidade": perda_transf.quantidade,
                "motivo": perda_transf.motivo,
                "origem": perda_transf.origem,
                "valor_centavos": perda_transf.valor_centavos,
                "status": perda_transf.status,
            },
        )
        if viagem_atual_id:
            repo.update_record("viagem", viagem_atual_id, {"status": VIAGEM_ENCERRADA})
        nova_viagem = _criar_viagem(
            repo,
            owner_id=owner_id,
            mensagem_id=mensagem_id,
            origem=nova_origem,
            now_iso=now_iso,
            produto=produto_origem,
            unidade=unidade_origem,
        )
        nova_viagem_id = str(nova_viagem["$id"])
        compra_transf = Compra(
            owner_id=owner_id,
            viagem_id=nova_viagem_id,
            parceiro_id="",
            quantidade=qtd_sobra,
            preco_unit_centavos=custo_medio,
            origem=ORIGEM_LANCAMENTO_TRANSFERENCIA,
            status=CONFIRMADO,
        )
        compra_doc_id = build_appwrite_id(f"compra_transf_{mensagem_id}")
        repo.create_record_idempotent(
            "compra",
            compra_doc_id,
            {
                "owner_id": compra_transf.owner_id,
                "viagem_id": compra_transf.viagem_id,
                "parceiro_id": compra_transf.parceiro_id,
                "quantidade": compra_transf.quantidade,
                "preco_unit_centavos": compra_transf.preco_unit_centavos,
                "origem": compra_transf.origem,
                "status": compra_transf.status,
            },
        )
        repo.upsert_conversa(owner_id, ESTADO_OCIOSA, None, now_iso)
        custo_sobra_brl = formatar_centavos_brl(custo_sobra)
        unit_brl = formatar_centavos_brl(custo_medio)
        msg = (
            f"🚚 *Viagem aberta!* *{nova_origem}* ({nova_viagem['data']}).\n"
            f"🔄 *Sobra transferida:* {qtd_sobra} {un} pelo custo de {custo_sobra_brl} ({unit_brl}/{un}).\n"
            "_A viagem anterior foi encerrada. Pode mandar os novos lançamentos._"
        )
        evolution.send_text(owner_id, msg)
        return {
            "ok": True,
            "action": "trip_opened",
            "viagem_id": nova_viagem_id,
            "closed_viagem_id": viagem_atual_id,
            "transferencia": {
                "quantidade": qtd_sobra,
                "custo_medio_unit_centavos": custo_medio,
                "custo_sobra_centavos": custo_sobra,
                "perda_id": perda_doc_id,
                "compra_id": compra_doc_id,
            },
            "message": msg,
        }

    if qtd_sobra > 0 and modo == "perda":
        perda_desc = Perda(
            owner_id=owner_id,
            viagem_id=viagem_atual_id,
            quantidade=qtd_sobra,
            motivo="Sobra descartada no fechamento",
            origem=ORIGEM_LANCAMENTO_NORMAL,
            valor_centavos=0,
            status=CONFIRMADO,
        )
        perda_doc_id = build_appwrite_id(f"perda_fech_{mensagem_id}")
        repo.create_record_idempotent(
            "perda",
            perda_doc_id,
            {
                "owner_id": perda_desc.owner_id,
                "viagem_id": perda_desc.viagem_id,
                "quantidade": perda_desc.quantidade,
                "motivo": perda_desc.motivo,
                "origem": perda_desc.origem,
                "valor_centavos": perda_desc.valor_centavos,
                "status": perda_desc.status,
            },
        )
        if viagem_atual_id:
            repo.update_record("viagem", viagem_atual_id, {"status": VIAGEM_ENCERRADA})
        nova_viagem = _criar_viagem(
            repo,
            owner_id=owner_id,
            mensagem_id=mensagem_id,
            origem=nova_origem,
            now_iso=now_iso,
            produto=None,
            unidade=None,
        )
        repo.upsert_conversa(owner_id, ESTADO_OCIOSA, None, now_iso)
        msg = (
            f"🚚 *Viagem aberta!* *{nova_origem}* ({nova_viagem['data']}).\n"
            f"📉 *Sobra lançada como perda:* {qtd_sobra} {un} na viagem anterior.\n"
            "_A viagem anterior foi encerrada. Pode mandar os novos lançamentos._"
        )
        evolution.send_text(owner_id, msg)
        return {
            "ok": True,
            "action": "trip_opened",
            "viagem_id": str(nova_viagem["$id"]),
            "closed_viagem_id": viagem_atual_id,
            "perda_id": perda_doc_id,
            "message": msg,
        }

    if viagem_atual_id:
        repo.update_record("viagem", viagem_atual_id, {"status": VIAGEM_ENCERRADA})
    nova_viagem = _criar_viagem(
        repo,
        owner_id=owner_id,
        mensagem_id=mensagem_id,
        origem=nova_origem,
        now_iso=now_iso,
        produto=None,
        unidade=None,
    )
    repo.upsert_conversa(owner_id, ESTADO_OCIOSA, None, now_iso)
    if qtd_sobra > 0 and modo == "manter":
        msg = (
            f"🚚 *Viagem aberta!* *{nova_origem}* ({nova_viagem['data']}).\n"
            "_A viagem anterior foi encerrada mantendo o alerta de sobra. Pode mandar os novos lançamentos._"
        )
    else:
        msg = (
            f"🚚 *Viagem aberta!* *{nova_origem}* ({nova_viagem['data']}).\n"
            "_A viagem anterior foi encerrada. Pode mandar os novos lançamentos._"
        )
    evolution.send_text(owner_id, msg)
    return {
        "ok": True,
        "action": "trip_opened",
        "viagem_id": str(nova_viagem["$id"]),
        "closed_viagem_id": viagem_atual_id,
        "message": msg,
    }


def _executar_produto_diferente(
    repo: Any,
    evolution: Any,
    *,
    owner_id: str,
    mensagem_id: str,
    raw_id_anterior: str,
    raw_doc_anterior: dict[str, Any],
    json_anterior: dict[str, Any],
    now_iso: str,
    baixar_perda: bool,
) -> dict[str, Any]:
    viagem_atual_id = str(json_anterior.get("viagem_atual_id") or "")
    novo_produto = str(json_anterior.get("novo_produto") or "").strip() or None
    extracao = validar_json_extracao(json_anterior["extracao"])
    nova_unidade = (extracao.unidade or "").strip() or None
    parceiro_id = str(json_anterior.get("parceiro_id") or "")
    parceiro_nome = str(json_anterior.get("parceiro_nome") or "")
    qtd_sobra = int(json_anterior.get("qtd_sobra") or 0)
    unidade_atual = (json_anterior.get("unidade_atual") or "").strip() or "un"

    parceiro: Parceiro | None = None
    if parceiro_id:
        row_p = repo.get_record("parceiro", parceiro_id)
        if row_p is not None:
            parceiro = _row_to_parceiro(row_p)
        else:
            parceiro = Parceiro(
                id=parceiro_id,
                owner_id=owner_id,
                tipo=TIPO_FORNECEDOR,
                nome=parceiro_nome,
                nome_normalizado=normalizar_nome(parceiro_nome),
            )

    _atualizar_status_lancamento_raw(repo, raw_id_anterior, CONFIRMADO)
    if baixar_perda and qtd_sobra > 0 and viagem_atual_id:
        perda_desc = Perda(
            owner_id=owner_id,
            viagem_id=viagem_atual_id,
            quantidade=qtd_sobra,
            motivo="Sobra descartada no fechamento",
            origem=ORIGEM_LANCAMENTO_NORMAL,
            valor_centavos=0,
            status=CONFIRMADO,
        )
        perda_doc_id = build_appwrite_id(f"perda_prod_{mensagem_id}")
        repo.create_record_idempotent(
            "perda",
            perda_doc_id,
            {
                "owner_id": perda_desc.owner_id,
                "viagem_id": perda_desc.viagem_id,
                "quantidade": perda_desc.quantidade,
                "motivo": perda_desc.motivo,
                "origem": perda_desc.origem,
                "valor_centavos": perda_desc.valor_centavos,
                "status": perda_desc.status,
            },
        )
    if viagem_atual_id:
        repo.update_record("viagem", viagem_atual_id, {"status": VIAGEM_ENCERRADA})
    nova_viagem = _criar_viagem(
        repo,
        owner_id=owner_id,
        mensagem_id=mensagem_id,
        origem=_origem_padrao_brt(now_iso),
        now_iso=now_iso,
        produto=novo_produto,
        unidade=nova_unidade,
    )
    if baixar_perda and qtd_sobra > 0:
        prefixo_perda = f"📉 *Sobra ({qtd_sobra} {unidade_atual}) lançada como perda.*"
        prefixo_viagem = (
            f"🚚 *Nova viagem de {novo_produto} aberta!*" if novo_produto else ""
        )
        prefixo: str | None = " ".join(p for p in (prefixo_perda, prefixo_viagem) if p)
    else:
        prefixo = f"🚚 *Nova viagem de {novo_produto} aberta!*" if novo_produto else None
    return _finalizar_lancamento(
        repo,
        evolution,
        owner_id=owner_id,
        mensagem_id=mensagem_id,
        parceiro=parceiro,
        extracao=extracao,
        texto_original=raw_doc_anterior.get("transcricao"),
        now_iso=now_iso,
        viagem=nova_viagem,
        prefixo_msg=prefixo,
    )


def _executar_confirmar_aguardando(
    repo: Any,
    evolution: Any,
    *,
    owner_id: str,
    mensagem_id: str,
    raw_id_anterior: str,
    raw_doc_anterior: dict[str, Any],
    now_iso: str,
) -> dict[str, Any]:
    refs_anteriores = raw_doc_anterior.get("referencia_ids") or []
    json_anterior = _parse_json_safe(raw_doc_anterior.get("json_llm"))
    acao = json_anterior.get("_acao")

    if not refs_anteriores and acao == "encerrar_viagem":
        viagem_id = str(json_anterior.get("viagem_id") or "")
        origem = str(json_anterior.get("origem") or "Viagem")
        _atualizar_status_lancamento_raw(repo, raw_id_anterior, CONFIRMADO)
        if viagem_id:
            repo.update_record("viagem", viagem_id, {"status": VIAGEM_ENCERRADA})
        repo.upsert_conversa(owner_id, ESTADO_OCIOSA, None, now_iso)
        msg = (
            f"🏁 *Viagem encerrada!* *{origem}*.\n"
            "_Se precisar, mande_ `reabrir viagem`."
        )
        evolution.send_text(owner_id, msg)
        return {
            "ok": True,
            "action": "trip_closed",
            "viagem_id": viagem_id,
            "message": msg,
        }

    if not refs_anteriores and acao == "encerrar_e_abrir":
        qtd_sobra = int(json_anterior.get("qtd_sobra") or 0)
        return _executar_encerrar_e_abrir(
            repo,
            evolution,
            owner_id=owner_id,
            mensagem_id=mensagem_id,
            raw_id_anterior=raw_id_anterior,
            json_anterior=json_anterior,
            now_iso=now_iso,
            modo="transferir" if qtd_sobra > 0 else "normal",
        )

    if not refs_anteriores and acao == "produto_diferente":
        return _executar_produto_diferente(
            repo,
            evolution,
            owner_id=owner_id,
            mensagem_id=mensagem_id,
            raw_id_anterior=raw_id_anterior,
            raw_doc_anterior=raw_doc_anterior,
            json_anterior=json_anterior,
            now_iso=now_iso,
            baixar_perda=False,
        )

    if not refs_anteriores and acao == "gasto_sem_viagem":
        extracao_gasto = validar_json_extracao(json_anterior["extracao"])
        _atualizar_status_lancamento_raw(repo, raw_id_anterior, CANCELADO)
        nova_viagem = _criar_viagem(
            repo,
            owner_id=owner_id,
            mensagem_id=mensagem_id,
            origem=_origem_padrao_brt(now_iso),
            now_iso=now_iso,
            produto=None,
            unidade=None,
        )
        return _finalizar_lancamento(
            repo,
            evolution,
            owner_id=owner_id,
            mensagem_id=mensagem_id,
            parceiro=None,
            extracao=extracao_gasto,
            texto_original=raw_doc_anterior.get("transcricao"),
            now_iso=now_iso,
            viagem=nova_viagem,
            prefixo_msg=f"🚚 *Viagem aberta ({nova_viagem['origem']})!*",
        )

    if not refs_anteriores:
        # Rascunho de parceiro
        extracao_rascunho = validar_json_extracao(json_anterior)
        tipo_parceiro = (
            TIPO_FORNECEDOR if extracao_rascunho.tipo == "compra" else TIPO_CLIENTE
        )
        if not (extracao_rascunho.parceiro_nome or "").strip():
            papel = "fornecedor" if tipo_parceiro == TIPO_FORNECEDOR else "cliente"
            pergunta = f"👤 Qual é o nome do *{papel}*?"
            evolution.send_text(owner_id, pergunta)
            return {"ok": True, "action": "asked_partner", "question": pergunta}

        parceiro = _cadastrar_parceiro(
            repo,
            owner_id,
            tipo_parceiro,
            str(extracao_rascunho.parceiro_nome),
        )
        _atualizar_status_lancamento_raw(repo, raw_id_anterior, CANCELADO)
        return _processar_lancamento_com_parceiro(
            repo,
            evolution,
            owner_id=owner_id,
            mensagem_id=mensagem_id,
            parceiro=parceiro,
            extracao=extracao_rascunho,
            texto_original=raw_doc_anterior.get("transcricao"),
            now_iso=now_iso,
        )

    # Lançamento pendente normal (valor fora do padrão)
    _atualizar_status_lancamento_raw(repo, raw_id_anterior, CONFIRMADO)
    repo.upsert_conversa(owner_id, ESTADO_OCIOSA, raw_id_anterior, now_iso)

    viagem_aberta = repo.get_viagem_aberta(owner_id)
    if json_anterior.get("tipo") == "compra" and viagem_aberta is not None:
        try:
            ext_conf = validar_json_extracao(json_anterior)
            _atualizar_produto_unidade_viagem(repo, viagem_aberta, ext_conf)
        except ExtractionValidationError:
            pass

    msg = "✅ *Confirmado!* Lançamento registrado."
    tem_saida = any(
        isinstance(r, str) and (r.startswith("venda:") or r.startswith("perda:"))
        for r in refs_anteriores
    )
    if (
        tem_saida
        and viagem_aberta is not None
        and _verificar_estoque_zerado(repo, owner_id, str(viagem_aberta["$id"]))
    ):
        msg = f"{msg}\n_Estoque zerado! Mande `encerrar viagem` quando quiser fechar._"

    evolution.send_text(owner_id, msg)
    return {
        "ok": True,
        "action": "confirmed",
        "lancamento_raw_id": raw_id_anterior,
        "message": msg,
    }


def _despachar_extracao_ociosa(
    repo: Any,
    evolution: Any,
    *,
    owner_id: str,
    mensagem_id: str,
    extracao: ExtracaoResultado,
    texto_original: str | None,
    conversa: dict[str, Any] | None,
    now_iso: str,
) -> dict[str, Any]:
    tipo = extracao.tipo
    if tipo == "abrir_viagem":
        return _processar_abrir_viagem(
            repo,
            evolution,
            owner_id=owner_id,
            mensagem_id=mensagem_id,
            origem=extracao.origem,
            now_iso=now_iso,
        )
    if tipo == "encerrar_viagem":
        return _processar_encerrar_viagem(
            repo,
            evolution,
            owner_id=owner_id,
            mensagem_id=mensagem_id,
            now_iso=now_iso,
        )
    if tipo == "reabrir_viagem":
        return _processar_reabrir_viagem(repo, evolution, owner_id=owner_id)
    if tipo == "consulta":
        msg_resumo = _responder_resumo(repo, owner_id, now_iso=now_iso)
        evolution.send_text(owner_id, msg_resumo)
        return {"ok": True, "action": "summary_sent", "message": msg_resumo}
    if tipo == "ajuda":
        guia = _mensagem_guia()
        evolution.send_text(owner_id, guia)
        return {"ok": True, "action": "guide_sent", "message": guia}
    if tipo == "cancelar":
        return _desfazer_ultimo_ocioso(
            repo,
            evolution,
            owner_id=owner_id,
            conversa=conversa,
            now_iso=now_iso,
        )
    if tipo in {"desconhecido", "confirmar"}:
        evolution.send_text(owner_id, _MSG_DESCONHECIDO)
        return {"ok": True, "action": "unknown_intent", "message": _MSG_DESCONHECIDO}

    pergunta_valores = _verificar_valores_faltantes(extracao)
    if pergunta_valores is not None:
        _salvar_rascunho_generico(
            repo=repo,
            owner_id=owner_id,
            mensagem_id=mensagem_id,
            payload={
                "_acao": "completar_valores",
                "extracao": _extracao_to_dict(extracao),
            },
            transcricao=extracao.transcricao or texto_original or "",
            now_iso=now_iso,
        )
        evolution.send_text(owner_id, pergunta_valores)
        return {"ok": True, "action": "asked_values", "question": pergunta_valores}

    parceiro, pergunta = _resolver_parceiro(repo, owner_id, extracao)
    if pergunta is not None:
        _salvar_rascunho_parceiro(
            repo=repo,
            owner_id=owner_id,
            mensagem_id=mensagem_id,
            extracao=extracao,
            texto_original=texto_original,
            now_iso=now_iso,
        )
        evolution.send_text(owner_id, pergunta)
        return {"ok": True, "action": "asked_partner", "question": pergunta}

    return _processar_lancamento_com_parceiro(
        repo,
        evolution,
        owner_id=owner_id,
        mensagem_id=mensagem_id,
        parceiro=parceiro,
        extracao=extracao,
        texto_original=texto_original,
        now_iso=now_iso,
    )


def _processar_extracao_em_aguardando(
    repo: Any,
    evolution: Any,
    *,
    owner_id: str,
    mensagem_id: str,
    raw_id_anterior: str,
    raw_doc_anterior: dict[str, Any],
    extracao: ExtracaoResultado,
    texto_original: str | None,
    now_iso: str,
) -> dict[str, Any]:
    tipo = extracao.tipo
    if tipo == "confirmar":
        return _executar_confirmar_aguardando(
            repo,
            evolution,
            owner_id=owner_id,
            mensagem_id=mensagem_id,
            raw_id_anterior=raw_id_anterior,
            raw_doc_anterior=raw_doc_anterior,
            now_iso=now_iso,
        )
    if tipo == "cancelar":
        return _executar_cancelar_aguardando(
            repo,
            evolution,
            owner_id=owner_id,
            raw_id_anterior=raw_id_anterior,
            now_iso=now_iso,
        )
    if tipo == "consulta":
        msg_resumo = _responder_resumo(repo, owner_id, now_iso=now_iso)
        evolution.send_text(owner_id, msg_resumo)
        return {"ok": True, "action": "summary_sent", "message": msg_resumo}
    if tipo == "ajuda":
        guia = _mensagem_guia()
        evolution.send_text(owner_id, guia)
        return {"ok": True, "action": "guide_sent", "message": guia}
    if tipo in TIPOS_LANCAMENTO:
        _atualizar_status_lancamento_raw(repo, raw_id_anterior, CANCELADO)
        repo.upsert_conversa(owner_id, ESTADO_OCIOSA, None, now_iso)
        return _despachar_extracao_ociosa(
            repo,
            evolution,
            owner_id=owner_id,
            mensagem_id=mensagem_id,
            extracao=extracao,
            texto_original=texto_original,
            conversa=None,
            now_iso=now_iso,
        )

    # desconhecido ou comando de viagem enquanto aguarda -> mantém pendente vivo
    evolution.send_text(owner_id, _MSG_AGUARDANDO_LEMBRETE)
    return {
        "ok": True,
        "action": "pending_reminder",
        "lancamento_raw_id": raw_id_anterior,
        "message": _MSG_AGUARDANDO_LEMBRETE,
    }


def processar_mensagem(
    payload: dict[str, Any],
    repo: Any,
    evolution: Any,
    gemini: Any,
    *,
    now_iso: str | None = None,
) -> dict[str, Any]:
    """Orquestra o processamento completo de uma mensagem 1:1 recebida."""
    owner_id = str(payload.get("owner_id") or "").strip()
    mensagem_id = str(payload.get("mensagem_id") or "").strip()
    raw_message_id = str(payload.get("message_id") or mensagem_id).strip()
    effective_msg_id = mensagem_id or raw_message_id
    data = payload.get("data") or {}
    key = data.get("key") or {}

    if not owner_id:
        raise ValueError("owner_id ausente no payload de processar")

    agora = now_iso or datetime.now(timezone.utc).isoformat()
    texto, is_audio = _extrair_texto_e_audio(data)

    if not is_audio and texto is None:
        return {"ok": True, "ignored": "unsupported_message"}

    conversa = repo.get_conversa(owner_id)
    aguardando = (
        conversa is not None
        and conversa.get("estado") == ESTADO_AGUARDANDO
        and bool(conversa.get("ultimo_lancamento_raw_id"))
    )

    if aguardando:
        raw_id_anterior = str(conversa["ultimo_lancamento_raw_id"])
        raw_doc_anterior = repo.get_record("lancamento_raw", raw_id_anterior)
        if raw_doc_anterior is None:
            repo.upsert_conversa(owner_id, ESTADO_OCIOSA, None, agora)
            aguardando = False
        elif is_audio:
            try:
                media = evolution.get_base64_from_media_message(
                    message_id=raw_message_id,
                    remote_jid=key.get("remoteJid"),
                    from_me=bool(key.get("fromMe", False)),
                )
                extracao_audio = gemini.extract_from_audio(media.data, media.mime_type)
            except ExtractionValidationError:
                evolution.send_text(owner_id, _MSG_AGUARDANDO_LEMBRETE)
                return {
                    "ok": True,
                    "action": "pending_reminder",
                    "lancamento_raw_id": raw_id_anterior,
                    "message": _MSG_AGUARDANDO_LEMBRETE,
                }
            return _processar_extracao_em_aguardando(
                repo,
                evolution,
                owner_id=owner_id,
                mensagem_id=effective_msg_id,
                raw_id_anterior=raw_id_anterior,
                raw_doc_anterior=raw_doc_anterior,
                extracao=extracao_audio,
                texto_original=None,
                now_iso=agora,
            )
        elif texto is not None:
            cmd = _normalizar_comando(texto)
            if cmd in _CMDS_GUIA:
                guia = _mensagem_guia()
                evolution.send_text(owner_id, guia)
                return {"ok": True, "action": "guide_sent", "message": guia}
            if cmd in _CMDS_RESUMO:
                msg_resumo = _responder_resumo(repo, owner_id, now_iso=agora)
                evolution.send_text(owner_id, msg_resumo)
                return {"ok": True, "action": "summary_sent", "message": msg_resumo}
            if cmd in _CMDS_HOJE:
                msg_hoje = _responder_lista_hoje(repo, owner_id, now_iso=agora)
                evolution.send_text(owner_id, msg_hoje)
                return {"ok": True, "action": "today_list_sent", "message": msg_hoje}
            is_fiado, nome_fiado = _extrair_comando_fiado(texto)
            if is_fiado:
                msg_fiado = _responder_fiado(repo, owner_id, nome_cliente=nome_fiado)
                evolution.send_text(owner_id, msg_fiado)
                return {"ok": True, "action": "fiado_sent", "message": msg_fiado}
            alvo_desfaz = _extrair_alvo_desfaz(texto)
            if alvo_desfaz is not None:
                indice_desfaz, termo_desfaz = alvo_desfaz
                return _desfazer_por_alvo(
                    repo,
                    evolution,
                    owner_id=owner_id,
                    indice=indice_desfaz,
                    termo=termo_desfaz,
                    now_iso=agora,
                )
            if cmd in _CMDS_CANCELAR:
                return _executar_cancelar_aguardando(
                    repo,
                    evolution,
                    owner_id=owner_id,
                    raw_id_anterior=raw_id_anterior,
                    now_iso=agora,
                )
            if cmd in _CMDS_CONFIRMAR:
                return _executar_confirmar_aguardando(
                    repo,
                    evolution,
                    owner_id=owner_id,
                    mensagem_id=effective_msg_id,
                    raw_id_anterior=raw_id_anterior,
                    raw_doc_anterior=raw_doc_anterior,
                    now_iso=agora,
                )

            refs_anteriores = raw_doc_anterior.get("referencia_ids") or []
            json_anterior = _parse_json_safe(raw_doc_anterior.get("json_llm"))
            acao = json_anterior.get("_acao")

            if not refs_anteriores and acao == "encerrar_e_abrir":
                qtd_sobra_draft = int(json_anterior.get("qtd_sobra") or 0)
                if qtd_sobra_draft > 0:
                    if cmd in {"1", "transferir"}:
                        return _executar_encerrar_e_abrir(
                            repo,
                            evolution,
                            owner_id=owner_id,
                            mensagem_id=effective_msg_id,
                            raw_id_anterior=raw_id_anterior,
                            json_anterior=json_anterior,
                            now_iso=agora,
                            modo="transferir",
                        )
                    if cmd in {"2", "perda"}:
                        return _executar_encerrar_e_abrir(
                            repo,
                            evolution,
                            owner_id=owner_id,
                            mensagem_id=effective_msg_id,
                            raw_id_anterior=raw_id_anterior,
                            json_anterior=json_anterior,
                            now_iso=agora,
                            modo="perda",
                        )
                    if cmd in {"3", "manter"}:
                        return _executar_encerrar_e_abrir(
                            repo,
                            evolution,
                            owner_id=owner_id,
                            mensagem_id=effective_msg_id,
                            raw_id_anterior=raw_id_anterior,
                            json_anterior=json_anterior,
                            now_iso=agora,
                            modo="manter",
                        )

            if not refs_anteriores and acao == "produto_diferente":
                qtd_sobra_prod = int(json_anterior.get("qtd_sobra") or 0)
                if cmd in {"1", "manter"}:
                    return _executar_produto_diferente(
                        repo,
                        evolution,
                        owner_id=owner_id,
                        mensagem_id=effective_msg_id,
                        raw_id_anterior=raw_id_anterior,
                        raw_doc_anterior=raw_doc_anterior,
                        json_anterior=json_anterior,
                        now_iso=agora,
                        baixar_perda=False,
                    )
                if qtd_sobra_prod > 0 and cmd in {"2", "perda"}:
                    return _executar_produto_diferente(
                        repo,
                        evolution,
                        owner_id=owner_id,
                        mensagem_id=effective_msg_id,
                        raw_id_anterior=raw_id_anterior,
                        raw_doc_anterior=raw_doc_anterior,
                        json_anterior=json_anterior,
                        now_iso=agora,
                        baixar_perda=True,
                    )

            if not refs_anteriores and acao == "gasto_sem_viagem":
                extracao_gasto = validar_json_extracao(json_anterior["extracao"])
                _atualizar_status_lancamento_raw(repo, raw_id_anterior, CANCELADO)
                if cmd in {"2", "geral", "gasto geral", "sem viagem"}:
                    return _finalizar_lancamento(
                        repo,
                        evolution,
                        owner_id=owner_id,
                        mensagem_id=effective_msg_id,
                        parceiro=None,
                        extracao=extracao_gasto,
                        texto_original=raw_doc_anterior.get("transcricao") or texto,
                        now_iso=agora,
                        gasto_geral=True,
                    )
                origem_escolhida = (
                    _origem_padrao_brt(agora)
                    if cmd in {"1", "abrir", "nova viagem", "viagem"}
                    else " ".join(texto.split()).strip()
                )
                nova_viagem = _criar_viagem(
                    repo,
                    owner_id=owner_id,
                    mensagem_id=effective_msg_id,
                    origem=origem_escolhida,
                    now_iso=agora,
                    produto=None,
                    unidade=None,
                )
                return _finalizar_lancamento(
                    repo,
                    evolution,
                    owner_id=owner_id,
                    mensagem_id=effective_msg_id,
                    parceiro=None,
                    extracao=extracao_gasto,
                    texto_original=raw_doc_anterior.get("transcricao") or texto,
                    now_iso=agora,
                    viagem=nova_viagem,
                    prefixo_msg=f"🚚 *Viagem aberta ({origem_escolhida})!*",
                )

            if not refs_anteriores and acao == "completar_valores":
                raw_rascunho = dict(json_anterior.get("extracao") or {})
                merged = _aplicar_texto_valores(raw_rascunho, texto, gemini)
                if merged is None:
                    evolution.send_text(owner_id, _MSG_AGUARDANDO_LEMBRETE)
                    return {
                        "ok": True,
                        "action": "pending_reminder",
                        "lancamento_raw_id": raw_id_anterior,
                        "message": _MSG_AGUARDANDO_LEMBRETE,
                    }
                extracao_atualizada = validar_json_extracao(
                    merged, allow_incomplete=True
                )
                pergunta_restante = _verificar_valores_faltantes(extracao_atualizada)
                if pergunta_restante is not None:
                    repo.update_record(
                        "lancamento_raw",
                        raw_id_anterior,
                        {
                            "json_llm": json.dumps(
                                {
                                    "_acao": "completar_valores",
                                    "extracao": _extracao_to_dict(extracao_atualizada),
                                },
                                ensure_ascii=False,
                            )
                        },
                    )
                    repo.upsert_conversa(
                        owner_id, ESTADO_AGUARDANDO, raw_id_anterior, agora
                    )
                    evolution.send_text(owner_id, pergunta_restante)
                    return {
                        "ok": True,
                        "action": "asked_values",
                        "question": pergunta_restante,
                    }

                _atualizar_status_lancamento_raw(repo, raw_id_anterior, CANCELADO)
                repo.upsert_conversa(owner_id, ESTADO_OCIOSA, None, agora)
                texto_orig = raw_doc_anterior.get("transcricao") or texto
                parceiro, pergunta = _resolver_parceiro(
                    repo, owner_id, extracao_atualizada
                )
                if pergunta is not None:
                    _salvar_rascunho_parceiro(
                        repo=repo,
                        owner_id=owner_id,
                        mensagem_id=effective_msg_id,
                        extracao=extracao_atualizada,
                        texto_original=texto_orig,
                        now_iso=agora,
                    )
                    evolution.send_text(owner_id, pergunta)
                    return {"ok": True, "action": "asked_partner", "question": pergunta}
                return _processar_lancamento_com_parceiro(
                    repo,
                    evolution,
                    owner_id=owner_id,
                    mensagem_id=effective_msg_id,
                    parceiro=parceiro,
                    extracao=extracao_atualizada,
                    texto_original=texto_orig,
                    now_iso=agora,
                )

            if not refs_anteriores and not acao:
                # Rascunho de parceiro: texto informa o nome do parceiro
                extracao_rascunho = validar_json_extracao(json_anterior)
                nome_fornecido = " ".join(texto.split()).strip()
                raw_atualizado = _extracao_to_dict(extracao_rascunho)
                raw_atualizado["parceiro_nome"] = nome_fornecido
                extracao_rascunho = validar_json_extracao(raw_atualizado)
                parceiro, pergunta = _resolver_parceiro(repo, owner_id, extracao_rascunho)
                if pergunta is not None:
                    repo.update_record(
                        "lancamento_raw",
                        raw_id_anterior,
                        {"json_llm": json.dumps(raw_atualizado, ensure_ascii=False)},
                    )
                    repo.upsert_conversa(owner_id, ESTADO_AGUARDANDO, raw_id_anterior, agora)
                    evolution.send_text(owner_id, pergunta)
                    return {"ok": True, "action": "asked_partner", "question": pergunta}

                _atualizar_status_lancamento_raw(repo, raw_id_anterior, CANCELADO)
                return _processar_lancamento_com_parceiro(
                    repo,
                    evolution,
                    owner_id=owner_id,
                    mensagem_id=effective_msg_id,
                    parceiro=parceiro,
                    extracao=extracao_rascunho,
                    texto_original=raw_doc_anterior.get("transcricao") or texto,
                    now_iso=agora,
                )

            # Pendente normal ou rascunho especial de viagem/produto: extrai antes de cancelar
            try:
                extracao_texto = gemini.extract_from_text(texto)
            except ExtractionValidationError:
                evolution.send_text(owner_id, _MSG_AGUARDANDO_LEMBRETE)
                return {
                    "ok": True,
                    "action": "pending_reminder",
                    "lancamento_raw_id": raw_id_anterior,
                    "message": _MSG_AGUARDANDO_LEMBRETE,
                }
            return _processar_extracao_em_aguardando(
                repo,
                evolution,
                owner_id=owner_id,
                mensagem_id=effective_msg_id,
                raw_id_anterior=raw_id_anterior,
                raw_doc_anterior=raw_doc_anterior,
                extracao=extracao_texto,
                texto_original=texto,
                now_iso=agora,
            )

    # Fluxo em ESTADO_OCIOSA: comandos diretos de texto sem LLM
    if not is_audio and texto is not None:
        cmd_direto = _normalizar_comando(texto)
        if cmd_direto in _CMDS_GUIA:
            guia = _mensagem_guia()
            evolution.send_text(owner_id, guia)
            return {"ok": True, "action": "guide_sent", "message": guia}
        if cmd_direto in _CMDS_RESUMO:
            msg_resumo = _responder_resumo(repo, owner_id, now_iso=agora)
            evolution.send_text(owner_id, msg_resumo)
            return {"ok": True, "action": "summary_sent", "message": msg_resumo}
        if cmd_direto in _CMDS_HOJE:
            msg_hoje = _responder_lista_hoje(repo, owner_id, now_iso=agora)
            evolution.send_text(owner_id, msg_hoje)
            return {"ok": True, "action": "today_list_sent", "message": msg_hoje}
        is_fiado_ocioso, nome_fiado_ocioso = _extrair_comando_fiado(texto)
        if is_fiado_ocioso:
            msg_fiado = _responder_fiado(repo, owner_id, nome_cliente=nome_fiado_ocioso)
            evolution.send_text(owner_id, msg_fiado)
            return {"ok": True, "action": "fiado_sent", "message": msg_fiado}
        alvo_desfaz_ocioso = _extrair_alvo_desfaz(texto)
        if alvo_desfaz_ocioso is not None:
            indice_desfaz, termo_desfaz = alvo_desfaz_ocioso
            return _desfazer_por_alvo(
                repo,
                evolution,
                owner_id=owner_id,
                indice=indice_desfaz,
                termo=termo_desfaz,
                now_iso=agora,
            )
        if cmd_direto in _CMDS_DESFAZER_OCIOSO:
            return _desfazer_ultimo_ocioso(
                repo,
                evolution,
                owner_id=owner_id,
                conversa=conversa,
                now_iso=agora,
            )
        cmd_viagem = _extrair_comando_viagem_direto(texto)
        if cmd_viagem is not None:
            acao_viagem, origem_cmd = cmd_viagem
            if acao_viagem == "abrir_viagem":
                return _processar_abrir_viagem(
                    repo,
                    evolution,
                    owner_id=owner_id,
                    mensagem_id=effective_msg_id,
                    origem=origem_cmd,
                    now_iso=agora,
                )
            if acao_viagem == "encerrar_viagem":
                return _processar_encerrar_viagem(
                    repo,
                    evolution,
                    owner_id=owner_id,
                    mensagem_id=effective_msg_id,
                    now_iso=agora,
                )
            if acao_viagem == "reabrir_viagem":
                return _processar_reabrir_viagem(repo, evolution, owner_id=owner_id)

    try:
        if is_audio:
            media = evolution.get_base64_from_media_message(
                message_id=raw_message_id,
                remote_jid=key.get("remoteJid"),
                from_me=bool(key.get("fromMe", False)),
            )
            extracao = gemini.extract_from_audio(media.data, media.mime_type)
        else:
            extracao = gemini.extract_from_text(texto)  # type: ignore[arg-type]
    except ExtractionValidationError as exc:
        evolution.send_text(
            owner_id,
            "🤔 Não consegui entender os valores.\n"
            "_Tente algo como:_ \"comprei 100 caixas a 2,15 do Seu João\" ou mande `ajuda`.",
        )
        return {"ok": False, "error": "validation_error", "detail": str(exc)}

    return _despachar_extracao_ociosa(
        repo,
        evolution,
        owner_id=owner_id,
        mensagem_id=effective_msg_id,
        extracao=extracao,
        texto_original=texto,
        conversa=conversa,
        now_iso=agora,
    )


def handle_context(
    context: Any,
    repo: Any,
    evolution: Any,
    gemini: Any,
) -> Any:
    """Adapter de contexto Appwrite para ``processar_mensagem``."""
    payload = _parse_body(context.req)
    if payload is None:
        return context.res.json({"ok": False, "error": "invalid_json"}, 400)

    result = processar_mensagem(payload, repo, evolution, gemini)
    return context.res.json(result, 200)
