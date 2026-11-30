"""Entrypoint Appwrite Function ``webhook``."""

from __future__ import annotations

from typing import Any

from functions.common.appwrite_repo import AppwriteRepo
from functions.webhook.handler import handle_context


def main(context: Any) -> Any:
    """Entrypoint padrão do runtime Python 3.12 da Appwrite."""
    try:
        repo = AppwriteRepo.from_env()
        return handle_context(context, repo)
    except Exception as exc:
        context.error(f"Erro no webhook: {exc}")
        return context.res.json({"ok": False, "error": "internal_error"}, 500)
