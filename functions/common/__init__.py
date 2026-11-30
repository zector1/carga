"""Clientes e utilitários compartilhados entre as Appwrite Functions."""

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
