#!/usr/bin/env python3
"""Popula o PostgreSQL local com schema, viagem aberta e parceiros de teste.

Uso:
    python scripts/seed_local.py
    python scripts/seed_local.py --env-file api/.env --owner-id 5511999999999
"""

from __future__ import annotations

import argparse
import os
import sys
from datetime import date
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit, urlunsplit

import psycopg
from psycopg import sql
from psycopg.types.json import Jsonb

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from functions.common.ids import build_appwrite_id, normalizar_telefone  # noqa: E402

DEFAULT_ENV_FILE = "api/.env"
DEFAULT_SCHEMA_FILE = ROOT_DIR / "infra" / "postgres" / "schema.sql"


def parse_env_file(path: Path) -> dict[str, str]:
    """Lê variáveis KEY=VALUE simples de um arquivo ``.env``."""
    if not path.is_file():
        return {}

    values: dict[str, str] = {}
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[7:].strip()
        if "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip()
        if len(val) >= 2 and ((val[0] == val[-1] == '"') or (val[0] == val[-1] == "'")):
            val = val[1:-1]
        if key:
            values[key] = val
    return values


def normalize_pg_scheme(database_url: str) -> str:
    """Converte prefixo SQLAlchemy ``postgresql+psycopg://`` para ``postgresql://``."""
    if database_url.startswith("postgresql+psycopg://"):
        return "postgresql://" + database_url[len("postgresql+psycopg://") :]
    return database_url


def adapt_host_for_local_run(database_url: str) -> str:
    """Adapta host Docker ``postgres`` para ``127.0.0.1`` quando executado no host."""
    if Path("/.dockerenv").exists():
        return database_url

    parsed = urlsplit(database_url)
    if parsed.hostname != "postgres":
        return database_url

    userinfo, sep, hostport = parsed.netloc.rpartition("@")
    if hostport == "postgres" or hostport.startswith("postgres:"):
        new_hostport = "127.0.0.1" + hostport[len("postgres") :]
        new_netloc = f"{userinfo}{sep}{new_hostport}"
        return urlunsplit(
            (parsed.scheme, new_netloc, parsed.path, parsed.query, parsed.fragment)
        )
    return database_url


def redact_database_url(database_url: str) -> str:
    """Mascara a senha de uma ``DATABASE_URL`` para exibição segura em logs."""
    parsed = urlsplit(database_url)
    userinfo, sep, hostport = parsed.netloc.rpartition("@")
    if not sep:
        return database_url
    user, colon, _password = userinfo.partition(":")
    masked_userinfo = f"{user}:***" if colon else user
    return urlunsplit(
        (parsed.scheme, f"{masked_userinfo}@{hostport}", parsed.path, parsed.query, parsed.fragment)
    )


def extract_db_name(database_url: str) -> str:
    """Extrai o nome do banco alvo da URL (padrão: ``carga``)."""
    db_name = urlsplit(database_url).path.lstrip("/")
    return db_name or "carga"


def replace_db_name(database_url: str, db_name: str) -> str:
    """Retorna uma cópia da ``database_url`` apontando para ``db_name``."""
    parsed = urlsplit(database_url)
    return urlunsplit((parsed.scheme, parsed.netloc, f"/{db_name}", parsed.query, parsed.fragment))


def resolve_owner_ids(owner_id_arg: str | None, allowed_numbers_raw: str | None) -> list[str]:
    """Resolve a lista ordenada e sem duplicatas de ``owner_id`` para o seed."""
    if owner_id_arg:
        raw = owner_id_arg.strip()
        if "@" in raw or raw.lstrip("+").replace("-", "").replace(" ", "").isdigit():
            normalized = normalizar_telefone(raw)
            return [normalized] if normalized else []
        return [raw] if raw else []

    if not allowed_numbers_raw:
        return []

    owners: list[str] = []
    seen: set[str] = set()
    for item in allowed_numbers_raw.split(","):
        num = normalizar_telefone(item.strip())
        if num and num not in seen:
            seen.add(num)
            owners.append(num)
    return owners


def ensure_database_exists(database_url: str) -> bool:
    """Garante a existência do banco alvo via conexão no banco ``postgres``."""
    target_db = extract_db_name(database_url)
    if target_db == "postgres":
        return False

    admin_url = replace_db_name(database_url, "postgres")
    with psycopg.connect(admin_url, autocommit=True) as conn:
        row = conn.execute(
            "SELECT 1 FROM pg_database WHERE datname = %s",
            (target_db,),
        ).fetchone()
        if row is not None:
            return False
        conn.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(target_db)))
        return True


def apply_schema(conn: psycopg.Connection[Any], schema_path: Path) -> bool:
    """Executa ``schema.sql`` se existir. Retorna True se o arquivo foi aplicado."""
    if not schema_path.is_file():
        return False
    schema_sql = schema_path.read_text(encoding="utf-8").strip()
    if not schema_sql:
        return False
    conn.execute(schema_sql)
    return True


def _table_exists(conn: psycopg.Connection[Any], table_name: str) -> bool:
    row = conn.execute(
        """
        SELECT 1
        FROM information_schema.tables
        WHERE table_schema = 'public' AND table_name = %s
        """,
        (table_name,),
    ).fetchone()
    return row is not None


def _apelidos_is_jsonb(conn: psycopg.Connection[Any]) -> bool:
    row = conn.execute(
        """
        SELECT data_type
        FROM information_schema.columns
        WHERE table_schema = 'public'
          AND table_name = 'parceiro'
          AND column_name = 'apelidos'
        """,
    ).fetchone()
    return bool(row and str(row[0]).lower() == "jsonb")


def seed_owner_data(
    conn: psycopg.Connection[Any],
    owner_id: str,
    today_iso: str,
    apelidos_jsonb: bool,
) -> tuple[int, int]:
    """Insere viagem aberta e 2 parceiros de teste para ``owner_id`` de forma idempotente."""
    viagem_id = build_appwrite_id(f"viagem-local-{owner_id}")
    cur = conn.execute(
        """
        INSERT INTO viagem (id, owner_id, data, origem, status)
        VALUES (%s, %s, %s, %s, %s)
        ON CONFLICT (id) DO NOTHING
        """,
        (viagem_id, owner_id, today_iso, "CEASA", "aberta"),
    )
    viagens_inseridas = max(cur.rowcount or 0, 0)

    parceiros = [
        (
            build_appwrite_id(f"parceiro-local-forn-{owner_id}"),
            owner_id,
            "fornecedor",
            "João Silva",
            "joao silva",
            ["Seu João"],
        ),
        (
            build_appwrite_id(f"parceiro-local-cli-{owner_id}"),
            owner_id,
            "cliente",
            "Mercado Central",
            "mercado central",
            ["Central"],
        ),
    ]

    parceiros_inseridos = 0
    for pid, p_owner, tipo, nome, nome_norm, apelidos in parceiros:
        apelidos_val: Any = Jsonb(apelidos) if apelidos_jsonb else apelidos
        cur = conn.execute(
            """
            INSERT INTO parceiro (id, owner_id, tipo, nome, nome_normalizado, apelidos)
            VALUES (%s, %s, %s, %s, %s, %s)
            ON CONFLICT (id) DO NOTHING
            """,
            (pid, p_owner, tipo, nome, nome_norm, apelidos_val),
        )
        parceiros_inseridos += max(cur.rowcount or 0, 0)

    return viagens_inseridas, parceiros_inseridos


def _resolve_env_path(env_file: str) -> Path:
    candidate = Path(env_file)
    if candidate.is_file() or candidate.is_absolute():
        return candidate
    rooted = ROOT_DIR / candidate
    return rooted if rooted.is_file() else candidate


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Inicializa o banco PostgreSQL local e cria dados idempotentes de teste."
    )
    parser.add_argument(
        "--env-file",
        default=DEFAULT_ENV_FILE,
        help=f"Caminho do arquivo .env (padrão: {DEFAULT_ENV_FILE}).",
    )
    parser.add_argument(
        "--database-url",
        default=None,
        help="URL de conexão PostgreSQL (sobrescreve DATABASE_URL do .env).",
    )
    parser.add_argument(
        "--owner-id",
        default=None,
        help="Owner ID específico para o seed (sobrescreve ALLOWED_NUMBERS do .env).",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    env_path = _resolve_env_path(args.env_file)
    env_vars = parse_env_file(env_path)

    raw_db_url = args.database_url or env_vars.get("DATABASE_URL") or os.environ.get("DATABASE_URL")
    if not raw_db_url:
        print(
            f"Erro: DATABASE_URL não encontrada (passe --database-url ou configure {env_path}).",
            file=sys.stderr,
        )
        return 1

    database_url = normalize_pg_scheme(raw_db_url.strip())
    if not args.database_url:
        database_url = adapt_host_for_local_run(database_url)

    allowed_numbers_raw = env_vars.get("ALLOWED_NUMBERS") or os.environ.get("ALLOWED_NUMBERS")
    owner_ids = resolve_owner_ids(args.owner_id, allowed_numbers_raw)
    if not owner_ids:
        print(
            "Erro: nenhum owner_id encontrado (passe --owner-id ou configure ALLOWED_NUMBERS).",
            file=sys.stderr,
        )
        return 1

    safe_url = redact_database_url(database_url)
    print(f"Conectando em {safe_url}")

    try:
        created_db = ensure_database_exists(database_url)
        if created_db:
            print(f"Banco '{extract_db_name(database_url)}' criado.")
        else:
            print(f"Banco '{extract_db_name(database_url)}' já existe.")

        with psycopg.connect(database_url, autocommit=True) as conn:
            if apply_schema(conn, DEFAULT_SCHEMA_FILE):
                print(f"Schema aplicado: {DEFAULT_SCHEMA_FILE.relative_to(ROOT_DIR)}")
            else:
                print(
                    f"Aviso: schema não encontrado em {DEFAULT_SCHEMA_FILE.relative_to(ROOT_DIR)}; "
                    "pulando aplicação de DDL."
                )

            if not (_table_exists(conn, "viagem") and _table_exists(conn, "parceiro")):
                print(
                    "Erro: tabelas 'viagem' e 'parceiro' não existem no banco. "
                    "Verifique infra/postgres/schema.sql.",
                    file=sys.stderr,
                )
                return 1

            apelidos_jsonb = _apelidos_is_jsonb(conn)
            today_iso = date.today().isoformat()

            total_viagens = 0
            total_parceiros = 0
            with conn.transaction():
                for owner_id in owner_ids:
                    v_ins, p_ins = seed_owner_data(conn, owner_id, today_iso, apelidos_jsonb)
                    total_viagens += v_ins
                    total_parceiros += p_ins

            print(
                f"Seed concluído para {len(owner_ids)} owner(s): "
                f"{total_viagens} viagem(ns) inserida(s), "
                f"{total_parceiros} parceiro(s) inserido(s)."
            )
    except psycopg.Error as exc:
        print(f"Erro PostgreSQL ao executar seed ({safe_url}): {exc}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
