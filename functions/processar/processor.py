"""Lógica pura/orquestração do processamento de mensagens do WhatsApp."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from domain.entidades import (
    CANCELADO,
    CONFIRMADO,
    ORIGEM_MANUAL,
    PENDENTE,
    TIPO_CLIENTE,
    TIPO_FORNECEDOR,
    Compra,
    Gasto,
    Pagamento,
    Parceiro,
    Perda,
    Venda,
)
from domain.matching import encontrar_parceiro
from functions.common.gemini_extractor import ExtractionValidationError, ExtracaoResultado
from functions.common.ids import build_appwrite_id
from functions.common.money import formatar_centavos_brl

ESTADO_AGUARDANDO = "aguardando_confirmacao"
ESTADO_OCIOSA = "ociosa"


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
    apelidos = tuple(str(a) for a in apelidos_raw) if not isinstance(apelidos_raw, str) else (apelidos_raw,)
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
    return repo.update_record("lancamento_raw", raw_id, {"status": novo_status})


def _formatar_confirmacao_uma_linha(
    extracao: ExtracaoResultado,
    parceiro_nome: str | None,
) -> str:
    tipo = extracao.tipo
    if tipo in {"compra", "venda"}:
        qtd_total = sum(item.quantidade or 0 for item in extracao.itens)
        total_centavos = sum(
            (item.quantidade or 0) * (item.preco_unit_centavos or 0)
            for item in extracao.itens
        )
        prep = "de" if tipo == "compra" else "para"
        rotulo = "Compra" if tipo == "compra" else "Venda"
        alvo = f" {prep} {parceiro_nome}" if parceiro_nome else ""
        if len(extracao.itens) == 1:
            unit_str = formatar_centavos_brl(extracao.itens[0].preco_unit_centavos or 0)
            detalhe = f"{qtd_total} un{alvo} a {unit_str} (total {formatar_centavos_brl(total_centavos)})"
        else:
            detalhe = f"{qtd_total} un em {len(extracao.itens)} itens{alvo} (total {formatar_centavos_brl(total_centavos)})"
        msg = f"{rotulo}: {detalhe}. Responda 'sim' para confirmar ou 'desfaz' para cancelar."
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
        msg = f"Gasto ({cat}): {formatar_centavos_brl(total)}. Responda 'sim' para confirmar ou 'desfaz' para cancelar."
    elif tipo == "perda":
        qtd_total = sum(item.quantidade or 0 for item in extracao.itens)
        motivo = f" ({extracao.motivo})" if extracao.motivo else ""
        msg = f"Perda: {qtd_total} un{motivo}. Responda 'sim' para confirmar ou 'desfaz' para cancelar."
    else:
        valores = [
            item.valor_centavos for item in extracao.itens if item.valor_centavos is not None
        ]
        total = (
            extracao.valor_centavos
            if extracao.valor_centavos is not None
            else sum(valores)
        )
        alvo = f" de {parceiro_nome}" if parceiro_nome else ""
        msg = f"Pagamento{alvo}: {formatar_centavos_brl(total)}. Responda 'sim' para confirmar ou 'desfaz' para cancelar."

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
        return None, f"Qual é o nome do {papel}?"

    parceiros = [_row_to_parceiro(r) for r in repo.list_parceiros(owner_id)]
    resultado = encontrar_parceiro(nome_informado, parceiros, tipo=tipo_parceiro)

    if resultado.ambiguo:
        nomes = ", ".join(p.nome for p, _ in resultado.candidatos[:3])
        return (
            None,
            f"Encontrei mais de um parceiro parecido ({nomes}). Qual deles você quis dizer?",
        )

    if resultado.parceiro is None:
        return (
            None,
            f"Não encontrei '{nome_informado}' no cadastro. Pode confirmar o nome completo?",
        )

    return resultado.parceiro, None


def _persistir_pendentes(
    repo: Any,
    owner_id: str,
    mensagem_id: str,
    viagem_id: str,
    parceiro: Parceiro | None,
    extracao: ExtracaoResultado,
    texto_original: str | None,
    now_iso: str,
) -> tuple[str, list[str]]:
    referencia_ids: list[str] = []
    parceiro_id = (parceiro.id or "") if parceiro else ""

    if extracao.tipo == "compra":
        for idx, item in enumerate(extracao.itens):
            ent = Compra(
                owner_id=owner_id,
                viagem_id=viagem_id,
                parceiro_id=parceiro_id,
                quantidade=item.quantidade,  # type: ignore[arg-type]
                preco_unit_centavos=item.preco_unit_centavos,  # type: ignore[arg-type]
                status=PENDENTE,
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
                    "status": ent.status,
                },
            )
            referencia_ids.append(f"compra:{doc_id}")

    elif extracao.tipo == "venda":
        for idx, item in enumerate(extracao.itens):
            pago = (extracao.valor_pago_centavos or 0) if idx == 0 else 0
            ent = Venda(
                owner_id=owner_id,
                viagem_id=viagem_id,
                parceiro_id=parceiro_id,
                quantidade=item.quantidade,  # type: ignore[arg-type]
                preco_unit_centavos=item.preco_unit_centavos,  # type: ignore[arg-type]
                valor_pago_centavos=pago,
                vencimento=extracao.vencimento,
                status=PENDENTE,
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
                viagem_id=viagem_id,
                categoria=categoria,
                valor_centavos=val,  # type: ignore[arg-type]
                status=PENDENTE,
            )
            doc_id = build_appwrite_id(f"gasto_{mensagem_id}_{idx}")
            repo.create_record_idempotent(
                "gasto",
                doc_id,
                {
                    "owner_id": ent.owner_id,
                    "viagem_id": ent.viagem_id,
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
                viagem_id=viagem_id,
                quantidade=item.quantidade,  # type: ignore[arg-type]
                motivo=motivo,
                status=PENDENTE,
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
        data_hoje = now_iso[:10]
        for idx, val in enumerate(valores):
            ent = Pagamento(
                owner_id=owner_id,
                venda_id="",
                valor_centavos=val,  # type: ignore[arg-type]
                data=data_hoje,
                origem=ORIGEM_MANUAL,
            )
            doc_id = build_appwrite_id(f"pagamento_{mensagem_id}_{idx}")
            repo.create_record_idempotent(
                "pagamento",
                doc_id,
                {
                    "owner_id": ent.owner_id,
                    "venda_id": ent.venda_id,
                    "valor_centavos": ent.valor_centavos,
                    "data": ent.data,
                    "origem": ent.origem,
                    "status": PENDENTE,
                },
            )
            referencia_ids.append(f"pagamento:{doc_id}")

    lanc_raw_id = build_appwrite_id(f"raw_{mensagem_id}")
    repo.create_record_idempotent(
        "lancamento_raw",
        lanc_raw_id,
        {
            "owner_id": owner_id,
            "mensagem_id": mensagem_id,
            "transcricao": extracao.transcricao or texto_original or "",
            "json_llm": json.dumps(extracao.raw_json or {}, ensure_ascii=False),
            "status": PENDENTE,
            "referencia_ids": referencia_ids,
        },
    )
    repo.upsert_conversa(
        owner_id=owner_id,
        estado=ESTADO_AGUARDANDO,
        ultimo_lancamento_raw_id=lanc_raw_id,
        atualizado_em=now_iso,
    )
    return lanc_raw_id, referencia_ids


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
    data = payload.get("data") or {}
    key = data.get("key") or {}

    if not owner_id:
        raise ValueError("owner_id ausente no payload de processar")

    agora = now_iso or datetime.now(timezone.utc).isoformat()
    texto, is_audio = _extrair_texto_e_audio(data)

    conversa = repo.get_conversa(owner_id)
    aguardando = (
        conversa is not None
        and conversa.get("estado") == ESTADO_AGUARDANDO
        and bool(conversa.get("ultimo_lancamento_raw_id"))
    )

    if aguardando and texto is not None:
        cmd = texto.strip().lower()
        raw_id_anterior = str(conversa["ultimo_lancamento_raw_id"])
        if cmd == "sim":
            _atualizar_status_lancamento_raw(repo, raw_id_anterior, CONFIRMADO)
            repo.upsert_conversa(owner_id, ESTADO_OCIOSA, None, agora)
            evolution.send_text(owner_id, "Confirmado! Lançamento registrado.")
            return {
                "ok": True,
                "action": "confirmed",
                "lancamento_raw_id": raw_id_anterior,
            }
        if cmd == "desfaz":
            _atualizar_status_lancamento_raw(repo, raw_id_anterior, CANCELADO)
            repo.upsert_conversa(owner_id, ESTADO_OCIOSA, None, agora)
            evolution.send_text(owner_id, "Cancelado! Lançamento desfeito.")
            return {
                "ok": True,
                "action": "cancelled",
                "lancamento_raw_id": raw_id_anterior,
            }
        # Qualquer outra mensagem durante aguardando_confirmacao cancela o pendente anterior
        _atualizar_status_lancamento_raw(repo, raw_id_anterior, CANCELADO)
        repo.upsert_conversa(owner_id, ESTADO_OCIOSA, None, agora)
    elif aguardando and is_audio:
        raw_id_anterior = str(conversa["ultimo_lancamento_raw_id"])
        _atualizar_status_lancamento_raw(repo, raw_id_anterior, CANCELADO)
        repo.upsert_conversa(owner_id, ESTADO_OCIOSA, None, agora)

    if not is_audio and texto is None:
        return {"ok": True, "ignored": "unsupported_message"}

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
            "Não consegui entender os valores com precisão. Pode repetir a mensagem?",
        )
        return {"ok": False, "error": "validation_error", "detail": str(exc)}

    parceiro, pergunta = _resolver_parceiro(repo, owner_id, extracao)
    if pergunta is not None:
        evolution.send_text(owner_id, pergunta)
        return {"ok": True, "action": "asked_partner", "question": pergunta}

    viagem = repo.get_viagem_aberta(owner_id)
    viagem_id = str(viagem["$id"]) if viagem and viagem.get("$id") else ""

    lanc_raw_id, referencia_ids = _persistir_pendentes(
        repo=repo,
        owner_id=owner_id,
        mensagem_id=mensagem_id or raw_message_id,
        viagem_id=viagem_id,
        parceiro=parceiro,
        extracao=extracao,
        texto_original=texto,
        now_iso=agora,
    )

    nome_exibicao = parceiro.nome if parceiro else extracao.parceiro_nome
    confirmacao = _formatar_confirmacao_uma_linha(extracao, nome_exibicao)
    evolution.send_text(owner_id, confirmacao)

    return {
        "ok": True,
        "action": "pending_created",
        "lancamento_raw_id": lanc_raw_id,
        "referencia_ids": referencia_ids,
        "message": confirmacao,
    }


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
