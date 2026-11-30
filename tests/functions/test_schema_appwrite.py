"""Testes anti-drift validando o schema de appwrite.json contra o domínio e AppwriteRepo."""

from __future__ import annotations

import ast
import json
from pathlib import Path
from typing import Any

from domain.entidades import (
    ORIGENS_PAGAMENTO,
    STATUS_LANCAMENTO,
    STATUS_VIAGEM,
    TIPOS_PARCEIRO,
)
from functions.common.appwrite_repo import DEFAULT_TABLES
from functions.processar.processor import ESTADO_AGUARDANDO, ESTADO_OCIOSA

REPO_ROOT = Path(__file__).resolve().parents[2]


def _load_appwrite_config() -> dict[str, Any]:
    return json.loads((REPO_ROOT / "appwrite.json").read_text(encoding="utf-8"))


def _tables_by_id(cfg: dict[str, Any]) -> dict[str, dict[str, Any]]:
    tables = cfg.get("tables") or []
    return {tbl["$id"]: tbl for tbl in tables}


def _columns_by_key(table: dict[str, Any]) -> dict[str, dict[str, Any]]:
    cols = table.get("columns") or []
    return {col["key"]: col for col in cols}


def _index_columns_list(table: dict[str, Any]) -> list[list[str]]:
    out: list[list[str]] = []
    for idx in table.get("indexes") or []:
        cols = idx.get("columns") or idx.get("attributes") or []
        out.append(list(cols))
    return out


def test_appwrite_schema_contem_database_carga_e_todas_as_12_tabelas_sem_estoque() -> None:
    cfg = _load_appwrite_config()
    dbs = {db["$id"]: db for db in cfg.get("tablesDB") or []}
    assert "carga" in dbs
    assert dbs["carga"].get("enabled") is True

    tables = _tables_by_id(cfg)
    assert set(tables.keys()) == set(DEFAULT_TABLES.values())
    assert "estoque" not in tables

    for table_id, table in tables.items():
        assert table["databaseId"] == "carga", f"{table_id} deve pertencer ao database carga"
        assert table.get("$permissions", []) == [], f"{table_id} não deve ter permissões públicas"


def test_todas_as_tabelas_possuem_owner_id_obrigatorio_e_indexado() -> None:
    cfg = _load_appwrite_config()
    for table_id, table in _tables_by_id(cfg).items():
        cols = _columns_by_key(table)
        assert "owner_id" in cols, f"{table_id} sem coluna owner_id"
        assert cols["owner_id"].get("required") is True, f"{table_id}.owner_id deve ser obrigatório"

        index_cols = _index_columns_list(table)
        assert any(
            cols_idx and cols_idx[0] == "owner_id" for cols_idx in index_cols
        ), f"{table_id} precisa de índice iniciando em owner_id"


def test_tipos_estritos_dinheiro_quantidades_e_coordenadas() -> None:
    cfg = _load_appwrite_config()
    for table_id, table in _tables_by_id(cfg).items():
        for col in table.get("columns") or []:
            key = col["key"]
            col_type = col["type"]
            if key == "quantidade" or key.endswith("_centavos") or key.endswith("_bps"):
                assert col_type == "integer", (
                    f"{table_id}.{key} deve ser integer (encontrado {col_type!r})"
                )
            if col_type in {"double", "float"}:
                assert (table_id, key) in {("parceiro", "lat"), ("parceiro", "lng")}, (
                    f"Float não permitido em {table_id}.{key}"
                )


def test_enums_alinhados_com_dominio_e_processador() -> None:
    tables = _tables_by_id(_load_appwrite_config())
    expected_enums: dict[tuple[str, str], frozenset[str]] = {
        ("viagem", "status"): STATUS_VIAGEM,
        ("parceiro", "tipo"): TIPOS_PARCEIRO,
        ("compra", "status"): STATUS_LANCAMENTO,
        ("gasto", "status"): STATUS_LANCAMENTO,
        ("venda", "status"): STATUS_LANCAMENTO,
        ("pagamento", "status"): STATUS_LANCAMENTO,
        ("perda", "status"): STATUS_LANCAMENTO,
        ("lancamento_raw", "status"): STATUS_LANCAMENTO,
        ("pagamento", "origem"): ORIGENS_PAGAMENTO,
        ("conversa", "estado"): frozenset({ESTADO_OCIOSA, ESTADO_AGUARDANDO}),
    }
    for (table_id, col_key), expected_values in expected_enums.items():
        col = _columns_by_key(tables[table_id])[col_key]
        assert col.get("format") == "enum", f"{table_id}.{col_key} deve ter format='enum'"
        assert set(col.get("elements") or []) == set(expected_values), (
            f"Enum divergente em {table_id}.{col_key}"
        )


def test_campos_usados_pelo_repo_processor_e_summary_existem_com_obrigatoriedade_compativel() -> None:
    tables = _tables_by_id(_load_appwrite_config())

    campos_por_tabela: dict[str, set[str]] = {
        "mensagem": {"owner_id", "recebida_em"},
        "conversa": {"owner_id", "estado", "ultimo_lancamento_raw_id", "atualizado_em"},
        "parceiro": {
            "owner_id",
            "tipo",
            "nome",
            "nome_normalizado",
            "apelidos",
            "telefone",
            "lat",
            "lng",
        },
        "viagem": {"owner_id", "data", "origem", "status"},
        "compra": {
            "owner_id",
            "viagem_id",
            "parceiro_id",
            "quantidade",
            "preco_unit_centavos",
            "status",
        },
        "venda": {
            "owner_id",
            "viagem_id",
            "parceiro_id",
            "quantidade",
            "preco_unit_centavos",
            "valor_pago_centavos",
            "vencimento",
            "status",
        },
        "gasto": {
            "owner_id",
            "viagem_id",
            "categoria",
            "valor_centavos",
            "comprovante_file_id",
            "status",
        },
        "pagamento": {
            "owner_id",
            "venda_id",
            "valor_centavos",
            "data",
            "origem",
            "status",
        },
        "perda": {"owner_id", "viagem_id", "quantidade", "motivo", "status"},
        "lancamento_raw": {
            "owner_id",
            "mensagem_id",
            "transcricao",
            "json_llm",
            "status",
            "referencia_ids",
        },
        "parametros": {
            "owner_id",
            "preco_venda_esperado_centavos",
            "custo_rota_centavos",
            "perda_min_bps",
            "perda_max_bps",
        },
        "produto": {"owner_id", "nome", "unidade"},
    }

    for table_id, expected_cols in campos_por_tabela.items():
        cols = _columns_by_key(tables[table_id])
        missing = expected_cols - set(cols.keys())
        assert not missing, f"Colunas faltando em {table_id}: {sorted(missing)}"

    # Campos onde processor/repo gravam "" ou None não podem ser required=True
    opcionais = {
        ("compra", "viagem_id"),
        ("compra", "parceiro_id"),
        ("venda", "viagem_id"),
        ("venda", "parceiro_id"),
        ("venda", "valor_pago_centavos"),
        ("venda", "vencimento"),
        ("gasto", "viagem_id"),
        ("gasto", "comprovante_file_id"),
        ("pagamento", "venda_id"),
        ("pagamento", "status"),
        ("perda", "viagem_id"),
        ("perda", "motivo"),
        ("lancamento_raw", "transcricao"),
        ("lancamento_raw", "referencia_ids"),
        ("conversa", "ultimo_lancamento_raw_id"),
        ("parceiro", "nome_normalizado"),
        ("parceiro", "apelidos"),
        ("parceiro", "telefone"),
        ("parceiro", "lat"),
        ("parceiro", "lng"),
    }
    for table_id, col_key in opcionais:
        col = _columns_by_key(tables[table_id])[col_key]
        assert col.get("required") is False, f"{table_id}.{col_key} deve ter required=False"

    assert _columns_by_key(tables["parceiro"])["apelidos"].get("array") is True
    assert _columns_by_key(tables["lancamento_raw"])["referencia_ids"].get("array") is True


def test_indices_cobrem_todas_as_consultas_do_appwrite_repo() -> None:
    tables = _tables_by_id(_load_appwrite_config())

    required_indexes: dict[str, list[list[str]]] = {
        "viagem": [["owner_id", "status"], ["status"]],
        "compra": [["owner_id", "viagem_id", "status"], ["owner_id", "status"]],
        "venda": [["owner_id", "viagem_id", "status"], ["owner_id", "status"]],
        "gasto": [["owner_id", "viagem_id", "status"], ["owner_id", "status"]],
        "perda": [["owner_id", "viagem_id", "status"], ["owner_id", "status"]],
        "parceiro": [["owner_id"]],
        "conversa": [["owner_id"]],
        "mensagem": [["owner_id"]],
        "lancamento_raw": [["owner_id"]],
        "pagamento": [["owner_id"]],
        "parametros": [["owner_id"]],
        "produto": [["owner_id"]],
    }

    for table_id, expected_prefixes in required_indexes.items():
        index_cols = _index_columns_list(tables[table_id])
        for prefix in expected_prefixes:
            assert any(
                cols[: len(prefix)] == prefix for cols in index_cols
            ), f"{table_id} sem índice cobrindo {prefix} (encontrados: {index_cols})"

    # Checagem via AST de Query.equal("<campo>", ...) em appwrite_repo.py
    repo_src = (REPO_ROOT / "functions" / "common" / "appwrite_repo.py").read_text(
        encoding="utf-8"
    )
    tree = ast.parse(repo_src)
    queried_fields: set[str] = set()
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id == "Query"
            and node.func.attr == "equal"
            and node.args
            and isinstance(node.args[0], ast.Constant)
            and isinstance(node.args[0].value, str)
        ):
            queried_fields.add(node.args[0].value)

    assert queried_fields == {"owner_id", "status", "viagem_id"}
