"""Empacota as Appwrite Functions copiando domain/ e functions/common/ para build/<function>/."""

from __future__ import annotations

import argparse
import shutil
from pathlib import Path

FUNCTIONS_DISPONIVEIS = ("webhook", "processar", "resumo_noturno")
_IGNORE = shutil.ignore_patterns("__pycache__", "*.pyc", ".pytest_cache", ".env", "*.env")


def empacotar_function(
    repo_root: Path,
    function_name: str,
    build_root: Path | None = None,
) -> Path:
    """Empacota uma function específica em ``build/<function_name>/``."""
    if function_name not in FUNCTIONS_DISPONIVEIS:
        raise ValueError(f"Function desconhecida: {function_name!r}")

    destino_base = build_root if build_root is not None else (repo_root / "build")
    destino = destino_base / function_name
    if destino.exists():
        shutil.rmtree(destino)
    destino.mkdir(parents=True, exist_ok=True)

    # 1. Copia domain/
    shutil.copytree(repo_root / "domain", destino / "domain", ignore=_IGNORE)

    # 2. Copia functions/__init__.py, functions/common/ e functions/<function_name>/
    destino_functions = destino / "functions"
    destino_functions.mkdir(parents=True, exist_ok=True)
    shutil.copy2(repo_root / "functions" / "__init__.py", destino_functions / "__init__.py")
    shutil.copytree(
        repo_root / "functions" / "common",
        destino_functions / "common",
        ignore=_IGNORE,
    )
    shutil.copytree(
        repo_root / "functions" / function_name,
        destino_functions / function_name,
        ignore=_IGNORE,
    )

    # 3. Copia requirements.txt para a raiz do pacote para o comando pip install
    req_src = repo_root / "functions" / function_name / "requirements.txt"
    if req_src.exists():
        shutil.copy2(req_src, destino / "requirements.txt")

    return destino


def empacotar_todas(
    repo_root: Path,
    build_root: Path | None = None,
    nomes: tuple[str, ...] = FUNCTIONS_DISPONIVEIS,
) -> list[Path]:
    """Empacota todas as Appwrite Functions listadas."""
    return [empacotar_function(repo_root, nome, build_root=build_root) for nome in nomes]


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Empacota Appwrite Functions em build/<function>/ para deploy."
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="Diretório de saída (padrão: <repo>/build).",
    )
    parser.add_argument(
        "--functions",
        nargs="+",
        choices=FUNCTIONS_DISPONIVEIS,
        default=list(FUNCTIONS_DISPONIVEIS),
        help="Lista de functions a empacotar.",
    )
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parent.parent
    caminhos = empacotar_todas(
        repo_root=repo_root,
        build_root=args.output_dir,
        nomes=tuple(args.functions),
    )
    for caminho in caminhos:
        print(f"Empacotado: {caminho}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
