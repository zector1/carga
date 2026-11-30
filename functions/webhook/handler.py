"""Lógica pura/orquestração do webhook da Evolution API v2."""

from __future__ import annotations

import hmac
import json
import os
from datetime import datetime, timezone
from typing import Any
from urllib.parse import parse_qs

from functions.common.ids import build_appwrite_id, normalizar_telefone


def _extrair_token(req: Any) -> str | None:
    query = getattr(req, "query", None)
    if isinstance(query, dict):
        token = query.get("token")
        if isinstance(token, str) and token:
            return token

    query_string = getattr(req, "query_string", None)
    if isinstance(query_string, str) and query_string:
        parsed_qs = parse_qs(query_string)
        tokens = parsed_qs.get("token")
        if tokens and tokens[0]:
            return tokens[0]

    headers = getattr(req, "headers", None)
    if isinstance(headers, dict):
        lowered = {str(k).lower(): str(v) for k, v in headers.items() if v is not None}
        for header_name in ("x-webhook-token", "x-token", "apikey"):
            val = lowered.get(header_name)
            if val:
                return val.strip()
        auth = lowered.get("authorization", "")
        if auth.lower().startswith("bearer "):
            return auth[7:].strip()
        if auth:
            return auth.strip()

    return None


def _tokens_match(provided: str | None, expected: str) -> bool:
    if not expected or not provided:
        return False
    return hmac.compare_digest(provided.encode("utf-8"), expected.encode("utf-8"))


def parse_allowed_numbers(raw_csv: str | None) -> set[str]:
    """Converte CSV de números permitidos em conjunto de dígitos normalizados."""
    if not raw_csv:
        return set()
    return {
        num
        for item in raw_csv.split(",")
        if (num := normalizar_telefone(item.strip()))
    }


def _resolver_remetente(
    payload: dict[str, Any], data: dict[str, Any], key: dict[str, Any]
) -> tuple[str, bool]:
    """Retorna ``(numero_normalizado, is_group)`` tratando JIDs ``@lid``."""
    remote_jid = str(key.get("remoteJid") or "")
    if "@g.us" in remote_jid:
        return "", True

    is_lid = "@lid" in remote_jid
    if is_lid:
        candidatos = [
            key.get("remoteJidAlt"),
            key.get("senderPn"),
            data.get("remoteJidAlt"),
            data.get("senderPn"),
            payload.get("sender"),
        ]
    else:
        candidatos = [
            remote_jid,
            key.get("remoteJidAlt"),
            key.get("senderPn"),
            data.get("remoteJidAlt"),
            data.get("senderPn"),
        ]

    for cand in candidatos:
        if not cand or not isinstance(cand, str):
            continue
        if "@g.us" in cand:
            return "", True
        if "@lid" in cand:
            continue
        numero = normalizar_telefone(cand)
        if numero:
            return numero, False

    return "", False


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


def processar_webhook(
    req: Any,
    repo: Any,
    *,
    webhook_token: str,
    allowed_numbers_csv: str,
    processar_function_id: str,
    now_iso: str | None = None,
) -> tuple[int, dict[str, Any]]:
    """Valida e despacha webhook da Evolution API v2 para ``processar``."""
    provided_token = _extrair_token(req)
    if not _tokens_match(provided_token, webhook_token):
        return 401, {"ok": False, "error": "unauthorized"}

    payload = _parse_body(req)
    if payload is None:
        return 400, {"ok": False, "error": "invalid_json"}

    if payload.get("event") != "messages.upsert":
        return 200, {"ok": True, "ignored": "event"}

    data = payload.get("data")
    if not isinstance(data, dict):
        return 200, {"ok": True, "ignored": "empty_data"}

    key = data.get("key")
    if not isinstance(key, dict):
        return 200, {"ok": True, "ignored": "empty_key"}

    if key.get("fromMe") is True:
        return 200, {"ok": True, "ignored": "from_me"}

    sender_number, is_group = _resolver_remetente(payload, data, key)
    if is_group:
        return 200, {"ok": True, "ignored": "group"}

    allowed_numbers = parse_allowed_numbers(allowed_numbers_csv)
    if not sender_number or sender_number not in allowed_numbers:
        return 200, {"ok": True, "ignored": "not_allowed"}

    raw_message_id = str(key.get("id") or "").strip()
    if not raw_message_id:
        return 400, {"ok": False, "error": "missing_message_id"}

    doc_id = build_appwrite_id(raw_message_id)
    recebida_em = now_iso or datetime.now(timezone.utc).isoformat()

    created, _ = repo.create_mensagem(
        doc_id=doc_id,
        owner_id=sender_number,
        recebida_em=recebida_em,
    )
    if not created:
        return 200, {"ok": True, "duplicate": True, "mensagem_id": doc_id}

    exec_payload = {
        "owner_id": sender_number,
        "mensagem_id": doc_id,
        "message_id": raw_message_id,
        "instance": payload.get("instance", ""),
        "data": data,
    }
    repo.trigger_processar(processar_function_id, exec_payload)

    return 200, {"ok": True, "queued": True, "mensagem_id": doc_id}


def handle_context(
    context: Any,
    repo: Any,
    *,
    webhook_token: str | None = None,
    allowed_numbers_csv: str | None = None,
    processar_function_id: str | None = None,
) -> Any:
    """Adapter de contexto Appwrite para ``processar_webhook``."""
    status_code, body = processar_webhook(
        context.req,
        repo,
        webhook_token=webhook_token
        if webhook_token is not None
        else os.environ.get("WEBHOOK_TOKEN", ""),
        allowed_numbers_csv=allowed_numbers_csv
        if allowed_numbers_csv is not None
        else os.environ.get("ALLOWED_NUMBERS", ""),
        processar_function_id=processar_function_id
        if processar_function_id is not None
        else os.environ.get("APPWRITE_PROCESSAR_FUNCTION_ID", "processar"),
    )
    return context.res.json(body, status_code)
