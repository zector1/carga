"""Entrypoint Appwrite Function ``processar``."""

from __future__ import annotations

from typing import Any

from functions.common.appwrite_repo import AppwriteRepo
from functions.common.evolution_client import EvolutionClient
from functions.common.gemini_extractor import GeminiExtractor
from functions.processar.processor import handle_context


def main(context: Any) -> Any:
    """Entrypoint padrão do runtime Python 3.12 da Appwrite."""
    evolution: EvolutionClient | None = None
    try:
        repo = AppwriteRepo.from_env()
        evolution = EvolutionClient.from_env()
        gemini = GeminiExtractor.from_env()
        return handle_context(context, repo, evolution, gemini)
    except Exception as exc:
        context.error(f"Erro em processar: {exc}")
        return context.res.json({"ok": False, "error": "internal_error"}, 500)
    finally:
        if evolution is not None:
            evolution.close()
