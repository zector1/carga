"""Testes anti-drift validando infra/postgres/schema.sql contra o domínio e PostgresRepo."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from api.postgres_repo import ALLOWED_TABLES, PostgresRepo
from domain.entidades import (
    ORIGENS_PAGAMENTO,
    STATUS_LANCAMENTO,
    STATUS_VIAGEM,
    TIPOS_PARCEIRO,
)
from functions.common.appwrite_repo import DEFAULT_TABLES
from functions.processar.processor import ESTADO_AGUARDANDO, ESTADO_OCIOSA

REPO_ROOT = Path(__file__).resolve().parents[2]
SCHEMA_PATH = REPO_ROOT / "infra" / "postgres" / "schema.sql"

_CREATE_TABLE_HEAD_RE = re.compile(
    r"CREATE\s+TABLE\s+(?:(IF\s+NOT\s+EXISTS)\s+)?([a-zA-Z_][a-zA-Z0-9_]*)\s*\(",
    re.IGNORECASE,
)
_CREATE_INDEX_RE = re.compile(
    r"CREATE\s+(?:(UNIQUE)\s+)?INDEX\s+(?:(IF\s+NOT\s+EXISTS)\s+)?"
    r"([a-zA-Z_][a-zA-Z0-9_]*)\s+ON\s+([a-zA-Z_][a-zA-Z0-9_]*)\s*\(([^)]+)\)"
    r"(?:\s+WHERE\s+([^;]+))?",
    re.IGNORECASE,
)
_ALTER_ADD_COLUMN_RE = re.compile(
    r"ALTER\s+TABLE\s+([a-zA-Z_][a-zA-Z0-9_]*)\s+ADD\s+COLUMN\s+(?:(IF\s+NOT\s+EXISTS)\s+)?"
    r"([a-zA-Z_][a-zA-Z0-9_]*)\s+([^;]+)",
    re.IGNORECASE,
)
_CHECK_IN_RE = re.compile(
    r"CHECK\s*\(\s*([a-zA-Z_][a-zA-Z0-9_]*)\s+IN\s*\(([^)]+)\)\s*\)",
    re.IGNORECASE,
)


@dataclass
class ParsedColumn:
    name: str
    raw: str
    upper: str


@dataclass
class ParsedTable:
    name: str
    if_not_exists: bool
    columns: dict[str, ParsedColumn]


@dataclass
class ParsedIndex:
    name: str
    if_not_exists: bool
    table: str
    columns: list[str]
    unique: bool = False
    where: str | None = None


def _strip_sql_comments(sql_text: str) -> str:
    lines = [
        line for line in sql_text.splitlines() if not line.lstrip().startswith("--")
    ]
    return "\n".join(lines)


def _split_top_level_commas(body: str) -> list[str]:
    parts: list[str] = []
    buf: list[str] = []
    depth = 0
    in_quote = False
    for ch in body:
        if ch == "'":
            in_quote = not in_quote
        elif not in_quote:
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
            elif ch == "," and depth == 0:
                item = "".join(buf).strip()
                if item:
                    parts.append(item)
                buf = []
                continue
        buf.append(ch)
    tail = "".join(buf).strip()
    if tail:
        parts.append(tail)
    return parts


def _parse_schema(sql_text: str) -> tuple[dict[str, ParsedTable], list[ParsedIndex]]:
    clean = _strip_sql_comments(sql_text)
    tables: dict[str, ParsedTable] = {}

    for match in _CREATE_TABLE_HEAD_RE.finditer(clean):
        if_not_exists = bool(match.group(1))
        table_name = match.group(2)
        start = match.end()
        depth = 1
        pos = start
        in_quote = False
        while pos < len(clean) and depth > 0:
            ch = clean[pos]
            if ch == "'":
                in_quote = not in_quote
            elif not in_quote:
                if ch == "(":
                    depth += 1
                elif ch == ")":
                    depth -= 1
            pos += 1
        body = clean[start : pos - 1]

        cols: dict[str, ParsedColumn] = {}
        for item in _split_top_level_commas(body):
            col_name = item.split(None, 1)[0]
            cols[col_name] = ParsedColumn(
                name=col_name,
                raw=item,
                upper=" ".join(item.upper().split()),
            )
        tables[table_name] = ParsedTable(
            name=table_name,
            if_not_exists=if_not_exists,
            columns=cols,
        )

    indexes: list[ParsedIndex] = []
    for match in _CREATE_INDEX_RE.finditer(clean):
        cols = [c.strip() for c in match.group(5).split(",") if c.strip()]
        where_raw = match.group(6)
        indexes.append(
            ParsedIndex(
                name=match.group(3),
                if_not_exists=bool(match.group(2)),
                table=match.group(4),
                columns=cols,
                unique=bool(match.group(1)),
                where=" ".join(where_raw.split()) if where_raw else None,
            )
        )

    return tables, indexes


def test_schema_postgres_idempotente_e_contem_12_tabelas_sem_estoque() -> None:
    sql_text = SCHEMA_PATH.read_text(encoding="utf-8")
    tables, indexes = _parse_schema(sql_text)

    assert set(tables.keys()) == set(DEFAULT_TABLES.values())
    assert set(tables.keys()) == set(ALLOWED_TABLES)
    assert "estoque" not in tables
    assert len(tables) == 12

    for table in tables.values():
        assert table.if_not_exists, f"{table.name} deve usar CREATE TABLE IF NOT EXISTS"
    assert indexes, "schema.sql deve declarar índices"
    for idx in indexes:
        assert idx.if_not_exists, f"{idx.name} deve usar CREATE INDEX IF NOT EXISTS"


def test_todas_as_tabelas_possuem_colunas_base_e_compativeis_com_postgres_repo() -> None:
    tables, indexes = _parse_schema(SCHEMA_PATH.read_text(encoding="utf-8"))

    for table_name, table in tables.items():
        cols = table.columns
        assert set(cols.keys()) == set(PostgresRepo.TABLE_COLUMNS[table_name]), (
            f"Colunas divergentes entre schema.sql e PostgresRepo.TABLE_COLUMNS em {table_name}"
        )

        assert "id" in cols and "TEXT PRIMARY KEY" in cols["id"].upper
        assert "owner_id" in cols and "TEXT NOT NULL" in cols["owner_id"].upper
        assert (
            "created_at" in cols
            and "TIMESTAMPTZ NOT NULL DEFAULT NOW()" in cols["created_at"].upper
        )
        assert (
            "updated_at" in cols
            and "TIMESTAMPTZ NOT NULL DEFAULT NOW()" in cols["updated_at"].upper
        )

        tbl_indexes = [idx.columns for idx in indexes if idx.table == table_name]
        assert any(
            idx_cols and idx_cols[0] == "owner_id" for idx_cols in tbl_indexes
        ), f"{table_name} precisa de índice iniciando em owner_id"


def test_tipos_estritos_bigint_double_precision_arrays_e_timestamps() -> None:
    tables, _ = _parse_schema(SCHEMA_PATH.read_text(encoding="utf-8"))

    for table_name, table in tables.items():
        for col_name, col in table.columns.items():
            if (
                col_name == "quantidade"
                or col_name.endswith("_centavos")
                or col_name.endswith("_bps")
            ):
                assert " BIGINT " in f" {col.upper} ", (
                    f"{table_name}.{col_name} deve ser BIGINT"
                )
            if "DOUBLE PRECISION" in col.upper:
                assert (table_name, col_name) in {
                    ("parceiro", "lat"),
                    ("parceiro", "lng"),
                }, f"DOUBLE PRECISION não permitido em {table_name}.{col_name}"

    assert "TEXT[] NOT NULL DEFAULT '{}'" in tables["parceiro"].columns["apelidos"].upper
    assert (
        "TEXT[] NOT NULL DEFAULT '{}'"
        in tables["lancamento_raw"].columns["referencia_ids"].upper
    )

    assert "TIMESTAMPTZ NOT NULL" in tables["mensagem"].columns["recebida_em"].upper
    assert "TIMESTAMPTZ NOT NULL" in tables["conversa"].columns["atualizado_em"].upper
    assert (
        "BIGINT NOT NULL DEFAULT 0 CHECK (VALOR_PAGO_CENTAVOS >= 0)"
        in tables["venda"].columns["valor_pago_centavos"].upper
    )
    assert (
        "BIGINT NOT NULL DEFAULT 0 CHECK (VALOR_CENTAVOS >= 0)"
        in tables["perda"].columns["valor_centavos"].upper
    )

    assert "CHECK (PERDA_MIN_BPS BETWEEN 0 AND 10000)" in (
        tables["parametros"].columns["perda_min_bps"].upper
    )
    assert "CHECK (PERDA_MAX_BPS BETWEEN 0 AND 10000)" in (
        tables["parametros"].columns["perda_max_bps"].upper
    )


def test_checks_alinhados_com_dominio_e_processador() -> None:
    tables, _ = _parse_schema(SCHEMA_PATH.read_text(encoding="utf-8"))

    expected_checks: dict[tuple[str, str], frozenset[str]] = {
        ("viagem", "status"): STATUS_VIAGEM,
        ("parceiro", "tipo"): TIPOS_PARCEIRO,
        ("compra", "status"): STATUS_LANCAMENTO,
        ("gasto", "status"): STATUS_LANCAMENTO,
        ("venda", "status"): STATUS_LANCAMENTO,
        ("pagamento", "status"): STATUS_LANCAMENTO,
        ("perda", "status"): STATUS_LANCAMENTO,
        ("lancamento_raw", "status"): STATUS_LANCAMENTO,
        ("pagamento", "origem"): ORIGENS_PAGAMENTO,
        ("compra", "origem"): frozenset({"normal", "transferencia"}),
        ("perda", "origem"): frozenset({"normal", "transferencia"}),
        ("conversa", "estado"): frozenset({ESTADO_OCIOSA, ESTADO_AGUARDANDO}),
    }

    for (table_name, col_name), expected_values in expected_checks.items():
        col_raw = tables[table_name].columns[col_name].raw
        match = _CHECK_IN_RE.search(col_raw)
        assert match is not None, f"{table_name}.{col_name} sem CHECK IN (...)"
        assert match.group(1) == col_name
        parsed_values = {
            item.strip().strip("'") for item in match.group(2).split(",")
        }
        assert parsed_values == set(expected_values), (
            f"CHECK divergente em {table_name}.{col_name}: {parsed_values}"
        )

    assert "DEFAULT 'PENDENTE'" in tables["pagamento"].columns["status"].upper
    assert "DEFAULT 'NORMAL'" in tables["compra"].columns["origem"].upper
    assert "DEFAULT 'NORMAL'" in tables["perda"].columns["origem"].upper


def test_colunas_opcionais_permitem_null() -> None:
    tables, _ = _parse_schema(SCHEMA_PATH.read_text(encoding="utf-8"))

    nullable_expected = {
        ("viagem", "produto"),
        ("viagem", "unidade"),
        ("compra", "viagem_id"),
        ("compra", "parceiro_id"),
        ("gasto", "viagem_id"),
        ("gasto", "comprovante_file_id"),
        ("venda", "viagem_id"),
        ("venda", "parceiro_id"),
        ("venda", "vencimento"),
        ("pagamento", "venda_id"),
        ("pagamento", "parceiro_id"),
        ("perda", "viagem_id"),
        ("perda", "motivo"),
        ("lancamento_raw", "transcricao"),
        ("conversa", "ultimo_lancamento_raw_id"),
        ("parceiro", "nome_normalizado"),
        ("parceiro", "telefone"),
        ("parceiro", "lat"),
        ("parceiro", "lng"),
    }
    for table_name, col_name in nullable_expected:
        col_upper = tables[table_name].columns[col_name].upper
        assert "NOT NULL" not in col_upper, (
            f"{table_name}.{col_name} deve permitir NULL"
        )


def test_indices_compostos_obrigatorios() -> None:
    _, indexes = _parse_schema(SCHEMA_PATH.read_text(encoding="utf-8"))

    by_table: dict[str, list[list[str]]] = {}
    for idx in indexes:
        by_table.setdefault(idx.table, []).append(idx.columns)

    required: dict[str, list[list[str]]] = {
        "viagem": [["owner_id"], ["owner_id", "status"], ["status"]],
        "parceiro": [["owner_id"], ["owner_id", "tipo"]],
        "compra": [["owner_id"], ["owner_id", "status"], ["owner_id", "viagem_id", "status"]],
        "gasto": [["owner_id"], ["owner_id", "status"], ["owner_id", "viagem_id", "status"]],
        "venda": [["owner_id"], ["owner_id", "status"], ["owner_id", "viagem_id", "status"]],
        "pagamento": [
            ["owner_id"],
            ["owner_id", "venda_id"],
            ["owner_id", "parceiro_id"],
            ["owner_id", "status"],
        ],
        "perda": [["owner_id"], ["owner_id", "status"], ["owner_id", "viagem_id", "status"]],
        "lancamento_raw": [
            ["owner_id"],
            ["owner_id", "mensagem_id"],
            ["owner_id", "status"],
        ],
        "mensagem": [["owner_id"]],
        "conversa": [["owner_id"]],
        "parametros": [["owner_id"]],
        "produto": [["owner_id"]],
    }

    for table_name, expected_list in required.items():
        found = by_table.get(table_name, [])
        for cols in expected_list:
            assert cols in found, (
                f"{table_name} sem índice exato {cols} (encontrados: {found})"
            )


def test_indice_unico_parcial_viagem_aberta_e_indice_pagamento_parceiro() -> None:
    _, indexes = _parse_schema(SCHEMA_PATH.read_text(encoding="utf-8"))
    by_name = {idx.name: idx for idx in indexes}

    assert "uq_viagem_owner_aberta" in by_name
    uq = by_name["uq_viagem_owner_aberta"]
    assert uq.unique is True
    assert uq.if_not_exists is True
    assert uq.table == "viagem"
    assert uq.columns == ["owner_id"]
    assert uq.where is not None and uq.where.lower() == "status = 'aberta'"

    assert "idx_pagamento_owner_parceiro" in by_name
    idx_pag = by_name["idx_pagamento_owner_parceiro"]
    assert idx_pag.unique is False
    assert idx_pag.if_not_exists is True
    assert idx_pag.table == "pagamento"
    assert idx_pag.columns == ["owner_id", "parceiro_id"]


def test_migracoes_alter_table_idempotentes_e_ordem_antes_dos_indices() -> None:
    clean = _strip_sql_comments(SCHEMA_PATH.read_text(encoding="utf-8"))
    alters: dict[tuple[str, str], tuple[bool, int]] = {}
    for match in _ALTER_ADD_COLUMN_RE.finditer(clean):
        table_name = match.group(1)
        if_not_exists = bool(match.group(2))
        col_name = match.group(3)
        alters[(table_name, col_name)] = (if_not_exists, match.start())

    expected_alters = {
        ("viagem", "produto"),
        ("viagem", "unidade"),
        ("pagamento", "parceiro_id"),
        ("compra", "origem"),
        ("perda", "origem"),
        ("perda", "valor_centavos"),
    }
    for key in expected_alters:
        assert key in alters, f"Faltando ALTER TABLE ... ADD COLUMN IF NOT EXISTS para {key}"
        assert alters[key][0] is True, f"ALTER TABLE para {key} deve usar IF NOT EXISTS"

    pos_uq = clean.index("uq_viagem_owner_aberta")
    pos_idx_pag = clean.index("idx_pagamento_owner_parceiro")
    last_alter_pos = max(alters[key][1] for key in expected_alters)
    assert last_alter_pos < pos_uq, "uq_viagem_owner_aberta deve rodar após os ALTER TABLE"
    assert last_alter_pos < pos_idx_pag, (
        "idx_pagamento_owner_parceiro deve rodar após ALTER TABLE pagamento ADD COLUMN IF NOT EXISTS parceiro_id"
    )
