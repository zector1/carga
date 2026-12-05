"""Pacote de testes da API; estende __path__ para não sombrear o pacote raiz ``api``."""

from __future__ import annotations

import importlib.util
from pathlib import Path

_REAL_API_INIT = Path(__file__).resolve().parents[2] / "api" / "__init__.py"
_REAL_API_DIR = str(_REAL_API_INIT.parent)

if _REAL_API_DIR not in __path__:
    __path__.insert(0, _REAL_API_DIR)

if _REAL_API_INIT.is_file():
    _spec = importlib.util.spec_from_file_location("_carga_real_api_init", _REAL_API_INIT)
    if _spec is not None and _spec.loader is not None:
        _mod = importlib.util.module_from_spec(_spec)
        _spec.loader.exec_module(_mod)
        for _attr in getattr(_mod, "__all__", ()):
            globals()[_attr] = getattr(_mod, _attr)
