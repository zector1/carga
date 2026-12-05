"""Clientes e utilitários compartilhados entre as Appwrite Functions."""

from __future__ import annotations

import importlib
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from functions.common.appwrite_repo import AppwriteRepo, ConflictError
    from functions.common.evolution_client import EvolutionClient, EvolutionError, MediaDownload
    from functions.common.gemini_extractor import (
        ExtractionValidationError,
        ExtracaoResultado,
        GeminiExtractor,
        ItemExtraido,
        validar_json_extracao,
    )
    from functions.common.ids import build_appwrite_id, is_valid_appwrite_id, normalizar_telefone
    from functions.common.money import formatar_centavos_brl

_EXPORTS: dict[str, tuple[str, str]] = {
    "AppwriteRepo": ("functions.common.appwrite_repo", "AppwriteRepo"),
    "ConflictError": ("functions.common.appwrite_repo", "ConflictError"),
    "EvolutionClient": ("functions.common.evolution_client", "EvolutionClient"),
    "EvolutionError": ("functions.common.evolution_client", "EvolutionError"),
    "MediaDownload": ("functions.common.evolution_client", "MediaDownload"),
    "ExtractionValidationError": (
        "functions.common.gemini_extractor",
        "ExtractionValidationError",
    ),
    "ExtracaoResultado": ("functions.common.gemini_extractor", "ExtracaoResultado"),
    "GeminiExtractor": ("functions.common.gemini_extractor", "GeminiExtractor"),
    "ItemExtraido": ("functions.common.gemini_extractor", "ItemExtraido"),
    "validar_json_extracao": ("functions.common.gemini_extractor", "validar_json_extracao"),
    "build_appwrite_id": ("functions.common.ids", "build_appwrite_id"),
    "is_valid_appwrite_id": ("functions.common.ids", "is_valid_appwrite_id"),
    "normalizar_telefone": ("functions.common.ids", "normalizar_telefone"),
    "formatar_centavos_brl": ("functions.common.money", "formatar_centavos_brl"),
}

__all__ = [
    "AppwriteRepo",
    "ConflictError",
    "EvolutionClient",
    "EvolutionError",
    "ExtractionValidationError",
    "ExtracaoResultado",
    "GeminiExtractor",
    "ItemExtraido",
    "MediaDownload",
    "build_appwrite_id",
    "formatar_centavos_brl",
    "is_valid_appwrite_id",
    "normalizar_telefone",
    "validar_json_extracao",
]


def __getattr__(name: str) -> Any:
    """Resolve exportações públicas sob demanda (PEP 562) para evitar imports pesados."""
    target = _EXPORTS.get(name)
    if target is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    module_name, attr_name = target
    value = getattr(importlib.import_module(module_name), attr_name)
    globals()[name] = value
    return value
