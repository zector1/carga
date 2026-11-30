"""Geração determinística de IDs do Appwrite e normalização de telefones/JIDs."""

from __future__ import annotations

import hashlib
import re

_APPWRITE_ID_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9._-]{0,35}$")
_DIGITS_RE = re.compile(r"\D+")


def is_valid_appwrite_id(value: str) -> bool:
    """Retorna True se ``value`` satisfaz as regras de ID do Appwrite."""
    return bool(value and _APPWRITE_ID_RE.fullmatch(value))


def build_appwrite_id(raw_id: str) -> str:
    """Converte ``raw_id`` em um ID válido do Appwrite (máx. 36 chars).

    Se ``raw_id`` já obedecer ``[a-zA-Z0-9][a-zA-Z0-9._-]{0,35}``, retorna-o
    inalterado; caso contrário, retorna SHA-256 hex truncado em 36 caracteres.
    """
    if is_valid_appwrite_id(raw_id):
        return raw_id
    return hashlib.sha256(raw_id.encode("utf-8")).hexdigest()[:36]


def normalizar_telefone(jid_ou_numero: str) -> str:
    """Extrai apenas os dígitos do número a partir de um JID ou telefone."""
    if not jid_ou_numero:
        return ""
    local = jid_ou_numero.split("@", 1)[0]
    sem_device = local.split(":", 1)[0]
    return _DIGITS_RE.sub("", sem_device)
