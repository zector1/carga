"""Repositório fino para Appwrite (TablesDB/Databases + Functions)."""

from __future__ import annotations

import json
import os
from typing import Any

from appwrite.client import Client
from appwrite.enums.execution_method import ExecutionMethod
from appwrite.exception import AppwriteException
from appwrite.query import Query
from appwrite.services.functions import Functions
from appwrite.services.tables_db import TablesDB

from functions.common.ids import build_appwrite_id

DEFAULT_TABLES = {
    "viagem": "viagem",
    "parceiro": "parceiro",
    "compra": "compra",
    "gasto": "gasto",
    "venda": "venda",
    "pagamento": "pagamento",
    "perda": "perda",
    "lancamento_raw": "lancamento_raw",
    "mensagem": "mensagem",
    "conversa": "conversa",
    "parametros": "parametros",
    "produto": "produto",
}


class ConflictError(Exception):
    """Erro lançado quando um registro já existe no Appwrite (HTTP 409)."""


def _normalize_row(row: Any) -> dict[str, Any]:
    """Converte Row/Document/dict do SDK Appwrite em dict plano com ``$id``."""
    if isinstance(row, dict):
        result = dict(row)
        nested = result.pop("data", None)
        if isinstance(nested, dict):
            merged = {**nested, **result}
            return merged
        return result

    data = getattr(row, "data", None)
    result = dict(data) if isinstance(data, dict) else {}
    row_id = getattr(row, "id", None) or getattr(row, "$id", None)
    if row_id is not None:
        result["$id"] = row_id
    created_at = getattr(row, "createdat", None) or getattr(row, "$createdAt", None)
    if created_at:
        result["$createdAt"] = created_at
    updated_at = getattr(row, "updatedat", None) or getattr(row, "$updatedAt", None)
    if updated_at:
        result["$updatedAt"] = updated_at
    return result


def _extract_rows(response: Any) -> list[dict[str, Any]]:
    if isinstance(response, dict):
        items = response.get("rows") or response.get("documents") or []
    else:
        items = getattr(response, "rows", None)
        if items is None:
            items = getattr(response, "documents", [])
    return [_normalize_row(item) for item in items]


def _is_conflict(exc: AppwriteException) -> bool:
    code = getattr(exc, "code", None)
    err_type = str(getattr(exc, "type", "") or "").lower()
    return code == 409 or "already_exists" in err_type or "duplicate" in err_type


def _is_not_found(exc: AppwriteException) -> bool:
    code = getattr(exc, "code", None)
    err_type = str(getattr(exc, "type", "") or "").lower()
    return code == 404 or "not_found" in err_type


class AppwriteRepo:
    """Adaptador injetável para persistência e execução assíncrona no Appwrite."""

    def __init__(
        self,
        database_id: str,
        tables_db: Any = None,
        databases: Any = None,
        functions: Any = None,
        table_ids: dict[str, str] | None = None,
    ) -> None:
        if tables_db is None and databases is None:
            raise ValueError("Informe tables_db ou databases para AppwriteRepo")
        self.database_id = database_id
        self.tables_db = tables_db
        self.databases = databases
        self.functions = functions
        self.table_ids = {**DEFAULT_TABLES, **(table_ids or {})}

    @classmethod
    def from_env(cls) -> AppwriteRepo:
        """Constrói ``AppwriteRepo`` a partir das variáveis de ambiente."""
        endpoint = os.environ["APPWRITE_ENDPOINT"]
        project_id = os.environ["APPWRITE_PROJECT_ID"]
        api_key = os.environ["APPWRITE_API_KEY"]
        database_id = os.environ.get("APPWRITE_DATABASE_ID", "carga")

        client = Client()
        client.set_endpoint(endpoint)
        client.set_project(project_id)
        client.set_key(api_key)

        return cls(
            database_id=database_id,
            tables_db=TablesDB(client),
            functions=Functions(client),
        )

    def _table(self, name: str) -> str:
        return self.table_ids.get(name, name)

    def create_record(self, table: str, doc_id: str, data: dict[str, Any]) -> dict[str, Any]:
        table_id = self._table(table)
        try:
            if self.tables_db is not None:
                row = self.tables_db.create_row(
                    database_id=self.database_id,
                    table_id=table_id,
                    row_id=doc_id,
                    data=data,
                )
            else:
                row = self.databases.create_document(
                    database_id=self.database_id,
                    collection_id=table_id,
                    document_id=doc_id,
                    data=data,
                )
            return _normalize_row(row)
        except AppwriteException as exc:
            if _is_conflict(exc):
                raise ConflictError(str(exc)) from exc
            raise

    def create_record_idempotent(
        self, table: str, doc_id: str, data: dict[str, Any]
    ) -> dict[str, Any]:
        """Cria um registro; se já existir (409), retorna o registro existente."""
        try:
            return self.create_record(table, doc_id, data)
        except ConflictError:
            existing = self.get_record(table, doc_id)
            if existing is not None:
                return existing
            raise

    def get_record(self, table: str, doc_id: str) -> dict[str, Any] | None:
        table_id = self._table(table)
        try:
            if self.tables_db is not None:
                row = self.tables_db.get_row(
                    database_id=self.database_id,
                    table_id=table_id,
                    row_id=doc_id,
                )
            else:
                row = self.databases.get_document(
                    database_id=self.database_id,
                    collection_id=table_id,
                    document_id=doc_id,
                )
            return _normalize_row(row)
        except AppwriteException as exc:
            if _is_not_found(exc):
                return None
            raise

    def update_record(
        self, table: str, doc_id: str, data: dict[str, Any]
    ) -> dict[str, Any]:
        table_id = self._table(table)
        if self.tables_db is not None:
            row = self.tables_db.update_row(
                database_id=self.database_id,
                table_id=table_id,
                row_id=doc_id,
                data=data,
            )
        else:
            row = self.databases.update_document(
                database_id=self.database_id,
                collection_id=table_id,
                document_id=doc_id,
                data=data,
            )
        return _normalize_row(row)

    def list_records(
        self, table: str, queries: list[str] | None = None
    ) -> list[dict[str, Any]]:
        table_id = self._table(table)
        if self.tables_db is not None:
            response = self.tables_db.list_rows(
                database_id=self.database_id,
                table_id=table_id,
                queries=queries,
            )
        else:
            response = self.databases.list_documents(
                database_id=self.database_id,
                collection_id=table_id,
                queries=queries,
            )
        return _extract_rows(response)

    def create_mensagem(
        self, doc_id: str, owner_id: str, recebida_em: str
    ) -> tuple[bool, dict[str, Any] | None]:
        """Registra a mensagem para idempotência; retorna ``(False, None)`` em 409."""
        try:
            doc = self.create_record(
                "mensagem",
                doc_id,
                {"owner_id": owner_id, "recebida_em": recebida_em},
            )
            return True, doc
        except ConflictError:
            return False, None

    def trigger_processar(self, function_id: str, payload: dict[str, Any]) -> Any:
        """Dispara a Appwrite Function ``processar`` de forma assíncrona."""
        if self.functions is None:
            raise RuntimeError("Serviço Functions não configurado no AppwriteRepo")
        return self.functions.create_execution(
            function_id=function_id,
            body=json.dumps(payload, ensure_ascii=False),
            xasync=True,
            path="/",
            method=ExecutionMethod.POST,
            headers={"Content-Type": "application/json"},
        )

    def get_conversa(self, owner_id: str) -> dict[str, Any] | None:
        doc_id = build_appwrite_id(f"conversa_{owner_id}")
        found = self.get_record("conversa", doc_id)
        if found is not None:
            return found
        rows = self.list_records(
            "conversa",
            queries=[Query.equal("owner_id", owner_id), Query.limit(1)],
        )
        return rows[0] if rows else None

    def upsert_conversa(
        self,
        owner_id: str,
        estado: str,
        ultimo_lancamento_raw_id: str | None,
        atualizado_em: str,
    ) -> dict[str, Any]:
        doc_id = build_appwrite_id(f"conversa_{owner_id}")
        payload = {
            "owner_id": owner_id,
            "estado": estado,
            "ultimo_lancamento_raw_id": ultimo_lancamento_raw_id or "",
            "atualizado_em": atualizado_em,
        }
        existing = self.get_record("conversa", doc_id)
        if existing is not None:
            return self.update_record("conversa", doc_id, payload)
        try:
            return self.create_record("conversa", doc_id, payload)
        except ConflictError:
            return self.update_record("conversa", doc_id, payload)

    def list_parceiros(self, owner_id: str) -> list[dict[str, Any]]:
        return self.list_records(
            "parceiro",
            queries=[Query.equal("owner_id", owner_id), Query.limit(200)],
        )

    def get_viagem_aberta(self, owner_id: str) -> dict[str, Any] | None:
        rows = self.list_records(
            "viagem",
            queries=[
                Query.equal("owner_id", owner_id),
                Query.equal("status", "aberta"),
                Query.limit(1),
            ],
        )
        return rows[0] if rows else None

    def list_viagens_abertas(self) -> list[dict[str, Any]]:
        return self.list_records(
            "viagem",
            queries=[Query.equal("status", "aberta"), Query.limit(100)],
        )

    def list_lancamentos(
        self,
        table: str,
        owner_id: str,
        viagem_id: str | None = None,
        status: str | None = None,
        created_after: str | None = None,
    ) -> list[dict[str, Any]]:
        queries = [Query.equal("owner_id", owner_id), Query.limit(500)]
        if viagem_id is not None:
            queries.append(Query.equal("viagem_id", viagem_id))
        if status is not None:
            queries.append(Query.equal("status", status))
        if created_after is not None:
            queries.append(Query.created_after(created_after))
        return self.list_records(table, queries=queries)
