"""Repositório PostgreSQL compatível com os contratos do AppwriteRepo."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Iterator
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit, urlunsplit

import psycopg
from psycopg import errors as pg_errors
from psycopg import sql
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

try:
    from functions.common.appwrite_repo import ConflictError
except ModuleNotFoundError:

    class ConflictError(Exception):  # type: ignore[no-redef]
        """Erro lançado quando um registro já existe (violação de unicidade)."""


from functions.common.ids import build_appwrite_id
from domain.matching import normalizar_nome

_DEFAULT_SCHEMA_PATH = (
    Path(__file__).resolve().parents[1] / "infra" / "postgres" / "schema.sql"
)
_COMMON_COLUMNS = frozenset({"id", "owner_id", "created_at", "updated_at"})
_ARRAY_COLUMNS = frozenset({"apelidos", "referencia_ids"})
_TIMESTAMP_COLUMNS = frozenset({"recebida_em", "atualizado_em"})

ALLOWED_TABLES: frozenset[str] = frozenset(
    {
        "viagem",
        "parceiro",
        "compra",
        "gasto",
        "venda",
        "pagamento",
        "perda",
        "lancamento_raw",
        "mensagem",
        "conversa",
        "parametros",
        "produto",
    }
)

TABLE_COLUMNS: dict[str, frozenset[str]] = {
    "viagem": _COMMON_COLUMNS | {"data", "origem", "produto", "unidade", "status"},
    "parceiro": _COMMON_COLUMNS
    | {"tipo", "nome", "nome_normalizado", "apelidos", "telefone", "lat", "lng"},
    "compra": _COMMON_COLUMNS
    | {"viagem_id", "parceiro_id", "quantidade", "preco_unit_centavos", "origem", "status"},
    "gasto": _COMMON_COLUMNS
    | {"viagem_id", "categoria", "valor_centavos", "comprovante_file_id", "status"},
    "venda": _COMMON_COLUMNS
    | {
        "viagem_id",
        "parceiro_id",
        "quantidade",
        "preco_unit_centavos",
        "valor_pago_centavos",
        "vencimento",
        "status",
    },
    "pagamento": _COMMON_COLUMNS
    | {"venda_id", "parceiro_id", "valor_centavos", "data", "origem", "status"},
    "perda": _COMMON_COLUMNS
    | {"viagem_id", "quantidade", "motivo", "origem", "valor_centavos", "status"},
    "lancamento_raw": _COMMON_COLUMNS
    | {"mensagem_id", "transcricao", "json_llm", "status", "referencia_ids"},
    "mensagem": _COMMON_COLUMNS | {"recebida_em"},
    "conversa": _COMMON_COLUMNS
    | {"estado", "ultimo_lancamento_raw_id", "atualizado_em"},
    "parametros": _COMMON_COLUMNS
    | {
        "preco_venda_esperado_centavos",
        "custo_rota_centavos",
        "perda_min_bps",
        "perda_max_bps",
    },
    "produto": _COMMON_COLUMNS | {"nome", "unidade"},
}


def ensure_database_exists(database_url: str) -> None:
    """Garante que o banco informado em ``database_url`` exista no servidor PostgreSQL."""
    parsed = urlsplit(database_url)
    db_name = parsed.path.lstrip("/")
    if not db_name or "/" in db_name:
        raise ValueError(f"database_url inválida (nome do banco ausente): {database_url!r}")

    admin_url = urlunsplit(parsed._replace(path="/postgres"))
    with psycopg.connect(admin_url, autocommit=True) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (db_name,))
            if cur.fetchone() is None:
                cur.execute(
                    sql.SQL("CREATE DATABASE {}").format(sql.Identifier(db_name))
                )


def _to_iso(value: Any) -> str:
    if isinstance(value, datetime):
        return value.isoformat()
    return str(value)


def _normalize_row(row: Any) -> dict[str, Any]:
    """Converte uma linha retornada pelo PostgreSQL para o formato esperado pelo domínio."""
    result = dict(row)

    row_id = result.pop("id", None)
    if row_id is not None:
        result["$id"] = row_id

    created_at = result.pop("created_at", None)
    if created_at is not None:
        result["$createdAt"] = _to_iso(created_at)

    updated_at = result.pop("updated_at", None)
    if updated_at is not None:
        result["$updatedAt"] = _to_iso(updated_at)

    for col in _TIMESTAMP_COLUMNS:
        if col in result and isinstance(result[col], datetime):
            result[col] = result[col].isoformat()

    for key, val in list(result.items()):
        if isinstance(val, datetime):
            result[key] = val.isoformat()
        elif type(val) is int:
            result[key] = val

    return result


def _adapt_value(column: str, value: Any) -> Any:
    """Normaliza valores Python antes do envio ao driver psycopg."""
    if column in _ARRAY_COLUMNS:
        if value is None:
            return []
        if isinstance(value, tuple):
            return list(value)
    return value


class PostgresRepo:
    """Adaptador PostgreSQL injetável com interface compatível com ``AppwriteRepo``."""

    ALLOWED_TABLES: frozenset[str] = ALLOWED_TABLES
    TABLE_COLUMNS: dict[str, frozenset[str]] = TABLE_COLUMNS

    def __init__(
        self,
        database_url: str,
        dispatcher: Callable[[str, dict[str, Any]], Any] | None = None,
        min_size: int = 1,
        max_size: int = 10,
        pool: Any = None,
    ) -> None:
        self.database_url = database_url
        self.dispatcher = dispatcher
        self.pool = (
            pool
            if pool is not None
            else ConnectionPool(
                conninfo=database_url,
                min_size=min_size,
                max_size=max_size,
                kwargs={"row_factory": dict_row},
                open=True,
            )
        )

    def _validate_table(self, table: str) -> str:
        if table not in self.ALLOWED_TABLES:
            raise ValueError(f"Tabela não permitida: {table!r}")
        return table

    def _validate_columns(self, table: str, columns: Iterable[str]) -> list[str]:
        allowed = self.TABLE_COLUMNS[table]
        cols = list(columns)
        for col in cols:
            if col not in allowed:
                raise ValueError(f"Coluna não permitida em {table}: {col!r}")
        return cols

    def ping(self) -> bool:
        """Executa consulta mínima de saúde no banco."""
        with self.pool.connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1 AS ok")
                return cur.fetchone() is not None

    def ensure_schema(self, schema_path: Path | None = None) -> None:
        """Aplica o DDL idempotente do ``schema.sql`` no banco configurado."""
        target = schema_path or _DEFAULT_SCHEMA_PATH
        ddl = target.read_text(encoding="utf-8")
        with self.pool.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(ddl)

    def close(self) -> None:
        """Fecha o pool de conexões."""
        self.pool.close()

    @contextmanager
    def owner_lock(self, owner_id: str) -> Iterator[None]:
        """Serializa operações concorrentes por ``owner_id`` usando advisory lock do PostgreSQL."""
        with self.pool.connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT pg_advisory_lock(hashtext(%s))", (owner_id,))
            try:
                yield
            finally:
                with conn.cursor() as cur:
                    cur.execute("SELECT pg_advisory_unlock(hashtext(%s))", (owner_id,))

    def _build_insert_query(
        self,
        table: str,
        doc_id: str,
        data: dict[str, Any],
        *,
        on_conflict_do_nothing: bool = False,
    ) -> tuple[sql.Composed, list[Any]]:
        self._validate_table(table)
        self._validate_columns(table, data.keys())

        extra_cols = [col for col in data if col != "id"]
        cols = ["id", *extra_cols]
        params = [doc_id, *(_adapt_value(col, data[col]) for col in extra_cols)]

        conflict_clause = (
            sql.SQL(" ON CONFLICT ({}) DO NOTHING").format(sql.Identifier("id"))
            if on_conflict_do_nothing
            else sql.SQL("")
        )
        query = sql.SQL(
            "INSERT INTO {tbl} ({cols}) VALUES ({placeholders}){conflict} RETURNING *"
        ).format(
            tbl=sql.Identifier(table),
            cols=sql.SQL(", ").join(sql.Identifier(c) for c in cols),
            placeholders=sql.SQL(", ").join(sql.Placeholder() for _ in cols),
            conflict=conflict_clause,
        )
        return query, params

    def create_record(
        self, table: str, doc_id: str, data: dict[str, Any]
    ) -> dict[str, Any]:
        """Insere um registro e lança ``ConflictError`` em caso de chave duplicada."""
        query, params = self._build_insert_query(table, doc_id, data)
        try:
            with self.pool.connection() as conn:
                with conn.cursor() as cur:
                    cur.execute(query, params)
                    row = cur.fetchone()
        except pg_errors.UniqueViolation as exc:
            raise ConflictError(str(exc)) from exc
        if row is None:
            raise RuntimeError(f"INSERT em {table} não retornou linha")
        return _normalize_row(row)

    def create_record_idempotent(
        self, table: str, doc_id: str, data: dict[str, Any]
    ) -> dict[str, Any]:
        """Insere registro com ``ON CONFLICT (id) DO NOTHING``; se já existir, busca e retorna."""
        query, params = self._build_insert_query(
            table, doc_id, data, on_conflict_do_nothing=True
        )
        with self.pool.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(query, params)
                row = cur.fetchone()
        if row is not None:
            return _normalize_row(row)

        existing = self.get_record(table, doc_id)
        if existing is not None:
            return existing
        raise RuntimeError(f"Registro {table}/{doc_id} não encontrado após conflito")

    def get_record(self, table: str, doc_id: str) -> dict[str, Any] | None:
        """Busca um registro por ``id``."""
        self._validate_table(table)
        query = sql.SQL("SELECT * FROM {tbl} WHERE {col_id} = %s LIMIT 1").format(
            tbl=sql.Identifier(table),
            col_id=sql.Identifier("id"),
        )
        with self.pool.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(query, (doc_id,))
                row = cur.fetchone()
        return _normalize_row(row) if row is not None else None

    def update_record(
        self, table: str, doc_id: str, data: dict[str, Any]
    ) -> dict[str, Any]:
        """Atualiza campos permitidos de um registro e renova ``updated_at``."""
        self._validate_table(table)
        cols = self._validate_columns(table, data.keys())
        if "id" in cols:
            raise ValueError(f"Coluna 'id' não pode ser atualizada em {table}")

        update_cols = [col for col in cols if col != "updated_at"]
        assignments = [
            sql.SQL("{} = %s").format(sql.Identifier(col)) for col in update_cols
        ]
        assignments.append(sql.SQL("{} = NOW()").format(sql.Identifier("updated_at")))

        params = [_adapt_value(col, data[col]) for col in update_cols]
        params.append(doc_id)

        query = sql.SQL(
            "UPDATE {tbl} SET {assignments} WHERE {col_id} = %s RETURNING *"
        ).format(
            tbl=sql.Identifier(table),
            assignments=sql.SQL(", ").join(assignments),
            col_id=sql.Identifier("id"),
        )
        with self.pool.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(query, params)
                row = cur.fetchone()
        if row is None:
            raise KeyError(f"Registro inexistente {table}/{doc_id}")
        return _normalize_row(row)

    def create_mensagem(
        self, doc_id: str, owner_id: str, recebida_em: str
    ) -> tuple[bool, dict[str, Any] | None]:
        """Registra mensagem de forma idempotente; retorna ``(False, None)`` em conflito."""
        query = sql.SQL(
            "INSERT INTO {tbl} ({c_id}, {c_owner}, {c_rec}) "
            "VALUES (%s, %s, %s) "
            "ON CONFLICT ({c_id}) DO NOTHING RETURNING *"
        ).format(
            tbl=sql.Identifier("mensagem"),
            c_id=sql.Identifier("id"),
            c_owner=sql.Identifier("owner_id"),
            c_rec=sql.Identifier("recebida_em"),
        )
        with self.pool.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(query, (doc_id, owner_id, recebida_em))
                row = cur.fetchone()
        if row is None:
            return False, None
        return True, _normalize_row(row)

    def trigger_processar(self, function_id: str, payload: dict[str, Any]) -> Any:
        """Dispara o processamento assíncrono via dispatcher injetado."""
        if self.dispatcher is None:
            raise RuntimeError("Dispatcher não configurado no PostgresRepo")
        return self.dispatcher(function_id, payload)

    def get_conversa(self, owner_id: str) -> dict[str, Any] | None:
        """Retorna a conversa do owner por ID determinístico ou fallback por ``owner_id``."""
        doc_id = build_appwrite_id(f"conversa_{owner_id}")
        found = self.get_record("conversa", doc_id)
        if found is not None:
            return found

        query = sql.SQL("SELECT * FROM {tbl} WHERE {c_owner} = %s LIMIT 1").format(
            tbl=sql.Identifier("conversa"),
            c_owner=sql.Identifier("owner_id"),
        )
        with self.pool.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(query, (owner_id,))
                row = cur.fetchone()
        return _normalize_row(row) if row is not None else None

    def upsert_conversa(
        self,
        owner_id: str,
        estado: str,
        ultimo_lancamento_raw_id: str | None,
        atualizado_em: str,
    ) -> dict[str, Any]:
        """Cria ou atualiza o estado da conversa de forma atômica."""
        doc_id = build_appwrite_id(f"conversa_{owner_id}")
        query = sql.SQL(
            "INSERT INTO {tbl} ({c_id}, {c_owner}, {c_estado}, {c_ultimo}, {c_atualizado}) "
            "VALUES (%s, %s, %s, %s, %s) "
            "ON CONFLICT ({c_id}) DO UPDATE SET "
            "{c_owner} = EXCLUDED.{c_owner}, "
            "{c_estado} = EXCLUDED.{c_estado}, "
            "{c_ultimo} = EXCLUDED.{c_ultimo}, "
            "{c_atualizado} = EXCLUDED.{c_atualizado}, "
            "{c_updated} = NOW() "
            "RETURNING *"
        ).format(
            tbl=sql.Identifier("conversa"),
            c_id=sql.Identifier("id"),
            c_owner=sql.Identifier("owner_id"),
            c_estado=sql.Identifier("estado"),
            c_ultimo=sql.Identifier("ultimo_lancamento_raw_id"),
            c_atualizado=sql.Identifier("atualizado_em"),
            c_updated=sql.Identifier("updated_at"),
        )
        params = (doc_id, owner_id, estado, ultimo_lancamento_raw_id, atualizado_em)
        with self.pool.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(query, params)
                row = cur.fetchone()
        if row is None:
            raise RuntimeError(f"Upsert em conversa falhou para {owner_id}")
        return _normalize_row(row)

    def list_parceiros(self, owner_id: str) -> list[dict[str, Any]]:
        """Lista até 200 parceiros do owner."""
        query = sql.SQL("SELECT * FROM {tbl} WHERE {c_owner} = %s LIMIT 200").format(
            tbl=sql.Identifier("parceiro"),
            c_owner=sql.Identifier("owner_id"),
        )
        with self.pool.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(query, (owner_id,))
                rows = cur.fetchall()
        return [_normalize_row(r) for r in rows]

    def list_produtos(self, owner_id: str) -> list[dict[str, Any]]:
        """Lista os produtos do owner ordenados alfabeticamente por nome."""
        query = sql.SQL(
            "SELECT * FROM {tbl} WHERE {c_owner} = %s ORDER BY LOWER({c_nome}) ASC"
        ).format(
            tbl=sql.Identifier("produto"),
            c_owner=sql.Identifier("owner_id"),
            c_nome=sql.Identifier("nome"),
        )
        with self.pool.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(query, (owner_id,))
                rows = cur.fetchall()
        return [_normalize_row(r) for r in rows]

    def upsert_produto(
        self, owner_id: str, nome: str, unidade: str
    ) -> dict[str, Any]:
        """Cria ou atualiza a unidade padrão de um produto do owner de forma atômica."""
        nome_limpo = " ".join(nome.split()).strip()
        doc_id = build_appwrite_id(f"produto_{owner_id}_{normalizar_nome(nome_limpo)}")
        query = sql.SQL(
            "INSERT INTO {tbl} ({c_id}, {c_owner}, {c_nome}, {c_unidade}) "
            "VALUES (%s, %s, %s, %s) "
            "ON CONFLICT ({c_id}) DO UPDATE SET "
            "{c_nome} = EXCLUDED.{c_nome}, "
            "{c_unidade} = EXCLUDED.{c_unidade}, "
            "{c_updated} = NOW() "
            "RETURNING *"
        ).format(
            tbl=sql.Identifier("produto"),
            c_id=sql.Identifier("id"),
            c_owner=sql.Identifier("owner_id"),
            c_nome=sql.Identifier("nome"),
            c_unidade=sql.Identifier("unidade"),
            c_updated=sql.Identifier("updated_at"),
        )
        params = (doc_id, owner_id, nome_limpo, unidade)
        with self.pool.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(query, params)
                row = cur.fetchone()
        if row is None:
            raise RuntimeError(f"Upsert em produto falhou para {owner_id}/{nome_limpo}")
        return _normalize_row(row)

    def get_viagem_aberta(self, owner_id: str) -> dict[str, Any] | None:
        """Retorna a viagem aberta mais recente do owner, se existir."""
        query = sql.SQL(
            "SELECT * FROM {tbl} WHERE {c_owner} = %s AND {c_status} = 'aberta' "
            "ORDER BY {c_created} DESC LIMIT 1"
        ).format(
            tbl=sql.Identifier("viagem"),
            c_owner=sql.Identifier("owner_id"),
            c_status=sql.Identifier("status"),
            c_created=sql.Identifier("created_at"),
        )
        with self.pool.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(query, (owner_id,))
                row = cur.fetchone()
        return _normalize_row(row) if row is not None else None

    def get_ultima_viagem_encerrada(self, owner_id: str) -> dict[str, Any] | None:
        """Retorna a última viagem encerrada do owner, se existir."""
        query = sql.SQL(
            "SELECT * FROM {tbl} WHERE {c_owner} = %s AND {c_status} = 'encerrada' "
            "ORDER BY {c_updated} DESC, {c_created} DESC LIMIT 1"
        ).format(
            tbl=sql.Identifier("viagem"),
            c_owner=sql.Identifier("owner_id"),
            c_status=sql.Identifier("status"),
            c_updated=sql.Identifier("updated_at"),
            c_created=sql.Identifier("created_at"),
        )
        with self.pool.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(query, (owner_id,))
                row = cur.fetchone()
        return _normalize_row(row) if row is not None else None

    def list_viagens_abertas(self) -> list[dict[str, Any]]:
        """Lista até 100 viagens com status 'aberta'."""
        query = sql.SQL(
            "SELECT * FROM {tbl} WHERE {c_status} = 'aberta' LIMIT 100"
        ).format(
            tbl=sql.Identifier("viagem"),
            c_status=sql.Identifier("status"),
        )
        with self.pool.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(query)
                rows = cur.fetchall()
        return [_normalize_row(r) for r in rows]

    def list_viagens(self, owner_id: str) -> list[dict[str, Any]]:
        """Lista todas as viagens do owner ordenadas por data e criação descendentes."""
        query = sql.SQL(
            "SELECT * FROM {tbl} WHERE {c_owner} = %s "
            "ORDER BY {c_data} DESC, {c_created} DESC"
        ).format(
            tbl=sql.Identifier("viagem"),
            c_owner=sql.Identifier("owner_id"),
            c_data=sql.Identifier("data"),
            c_created=sql.Identifier("created_at"),
        )
        with self.pool.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(query, (owner_id,))
                rows = cur.fetchall()
        return [_normalize_row(r) for r in rows]

    def get_parametros(self, owner_id: str) -> dict[str, Any] | None:
        """Retorna os parâmetros do Radar do owner por ID determinístico ou fallback por ``owner_id``."""
        doc_id = build_appwrite_id(f"parametros_{owner_id}")
        found = self.get_record("parametros", doc_id)
        if found is not None:
            return found

        query = sql.SQL("SELECT * FROM {tbl} WHERE {c_owner} = %s LIMIT 1").format(
            tbl=sql.Identifier("parametros"),
            c_owner=sql.Identifier("owner_id"),
        )
        with self.pool.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(query, (owner_id,))
                row = cur.fetchone()
        return _normalize_row(row) if row is not None else None

    def upsert_parametros(
        self,
        owner_id: str,
        preco_venda_esperado_centavos: int,
        custo_rota_centavos: int,
        perda_min_bps: int,
        perda_max_bps: int,
    ) -> dict[str, Any]:
        """Cria ou atualiza os parâmetros do Radar de Preço e Margem de forma atômica."""
        doc_id = build_appwrite_id(f"parametros_{owner_id}")
        query = sql.SQL(
            "INSERT INTO {tbl} ({c_id}, {c_owner}, {c_preco}, {c_custo}, {c_pmin}, {c_pmax}) "
            "VALUES (%s, %s, %s, %s, %s, %s) "
            "ON CONFLICT ({c_id}) DO UPDATE SET "
            "{c_owner} = EXCLUDED.{c_owner}, "
            "{c_preco} = EXCLUDED.{c_preco}, "
            "{c_custo} = EXCLUDED.{c_custo}, "
            "{c_pmin} = EXCLUDED.{c_pmin}, "
            "{c_pmax} = EXCLUDED.{c_pmax}, "
            "{c_updated} = NOW() "
            "RETURNING *"
        ).format(
            tbl=sql.Identifier("parametros"),
            c_id=sql.Identifier("id"),
            c_owner=sql.Identifier("owner_id"),
            c_preco=sql.Identifier("preco_venda_esperado_centavos"),
            c_custo=sql.Identifier("custo_rota_centavos"),
            c_pmin=sql.Identifier("perda_min_bps"),
            c_pmax=sql.Identifier("perda_max_bps"),
            c_updated=sql.Identifier("updated_at"),
        )
        params = (
            doc_id,
            owner_id,
            preco_venda_esperado_centavos,
            custo_rota_centavos,
            perda_min_bps,
            perda_max_bps,
        )
        with self.pool.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(query, params)
                row = cur.fetchone()
        if row is None:
            raise RuntimeError(f"Upsert em parametros falhou para {owner_id}")
        return _normalize_row(row)

    def list_lancamentos(
        self,
        table: str,
        owner_id: str,
        viagem_id: str | None = None,
        status: str | None = None,
        created_after: str | None = None,
        limit: int | None = None,
    ) -> list[dict[str, Any]]:
        """Lista lançamentos de uma tabela filtrados por owner e critérios opcionais."""
        self._validate_table(table)
        conditions = [sql.SQL("{} = %s").format(sql.Identifier("owner_id"))]
        params: list[Any] = [owner_id]

        if viagem_id is not None:
            self._validate_columns(table, ("viagem_id",))
            conditions.append(sql.SQL("{} = %s").format(sql.Identifier("viagem_id")))
            params.append(viagem_id)

        if status is not None:
            self._validate_columns(table, ("status",))
            conditions.append(sql.SQL("{} = %s").format(sql.Identifier("status")))
            params.append(status)

        if created_after is not None:
            conditions.append(
                sql.SQL("{} >= %s::timestamptz").format(sql.Identifier("created_at"))
            )
            params.append(created_after)

        limit_clause = sql.SQL("")
        if limit is not None:
            limit_clause = sql.SQL(" LIMIT %s")
            params.append(limit)

        query = sql.SQL(
            "SELECT * FROM {tbl} WHERE {where} ORDER BY {c_created} ASC{limit_clause}"
        ).format(
            tbl=sql.Identifier(table),
            where=sql.SQL(" AND ").join(conditions),
            c_created=sql.Identifier("created_at"),
            limit_clause=limit_clause,
        )
        with self.pool.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(query, params)
                rows = cur.fetchall()
        return [_normalize_row(r) for r in rows]
