"""Fakes em memória compartilhados pelos testes de functions (sem rede)."""

from __future__ import annotations

import json
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Any

from domain.matching import normalizar_nome
from functions.common.evolution_client import MediaDownload
from functions.common.ids import build_appwrite_id


@dataclass
class FakeReq:
    body: str | dict[str, Any] = ""
    headers: dict[str, str] = field(default_factory=dict)
    query: dict[str, str] = field(default_factory=dict)
    query_string: str = ""
    method: str = "POST"
    path: str = "/"


class FakeRes:
    def json(self, data: dict[str, Any], status_code: int = 200) -> tuple[int, dict[str, Any]]:
        return status_code, data


class FakeContext:
    def __init__(self, req: FakeReq | None = None) -> None:
        self.req = req or FakeReq()
        self.res = FakeRes()
        self.logs: list[str] = []
        self.errors: list[str] = []

    def log(self, msg: Any) -> None:
        self.logs.append(str(msg))

    def error(self, msg: Any) -> None:
        self.errors.append(str(msg))


class InMemoryRepo:
    """Repositório Appwrite em memória simulando TablesDB + Functions."""

    def __init__(self) -> None:
        self.tables: dict[str, dict[str, dict[str, Any]]] = {}
        self.executions: list[dict[str, Any]] = []
        self.locked_owners: list[str] = []

    @contextmanager
    def owner_lock(self, owner_id: str) -> Iterator[None]:
        self.locked_owners.append(owner_id)
        yield

    def _tbl(self, name: str) -> dict[str, dict[str, Any]]:
        return self.tables.setdefault(name, {})

    def seed(self, table: str, doc_id: str, data: dict[str, Any]) -> dict[str, Any]:
        row = {"$id": doc_id, **data}
        self._tbl(table)[doc_id] = row
        return dict(row)

    def create_record(self, table: str, doc_id: str, data: dict[str, Any]) -> dict[str, Any]:
        tbl = self._tbl(table)
        if doc_id in tbl:
            raise RuntimeError(f"Conflito 409 em {table}/{doc_id}")
        row = {"$id": doc_id, **data}
        tbl[doc_id] = row
        return dict(row)

    def create_record_idempotent(
        self, table: str, doc_id: str, data: dict[str, Any]
    ) -> dict[str, Any]:
        tbl = self._tbl(table)
        if doc_id in tbl:
            return dict(tbl[doc_id])
        return self.create_record(table, doc_id, data)

    def get_record(self, table: str, doc_id: str) -> dict[str, Any] | None:
        row = self._tbl(table).get(doc_id)
        return dict(row) if row is not None else None

    def update_record(self, table: str, doc_id: str, data: dict[str, Any]) -> dict[str, Any]:
        tbl = self._tbl(table)
        if doc_id not in tbl:
            raise KeyError(f"Registro inexistente {table}/{doc_id}")
        tbl[doc_id] = {**tbl[doc_id], **data}
        return dict(tbl[doc_id])

    def create_mensagem(
        self, doc_id: str, owner_id: str, recebida_em: str
    ) -> tuple[bool, dict[str, Any] | None]:
        tbl = self._tbl("mensagem")
        if doc_id in tbl:
            return False, None
        doc = self.create_record(
            "mensagem", doc_id, {"owner_id": owner_id, "recebida_em": recebida_em}
        )
        return True, doc

    def trigger_processar(self, function_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        entry = {
            "function_id": function_id,
            "payload": json.loads(json.dumps(payload)),
            "xasync": True,
        }
        self.executions.append(entry)
        return entry

    def get_conversa(self, owner_id: str) -> dict[str, Any] | None:
        doc_id = build_appwrite_id(f"conversa_{owner_id}")
        return self.get_record("conversa", doc_id)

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
        if doc_id in self._tbl("conversa"):
            return self.update_record("conversa", doc_id, payload)
        return self.create_record("conversa", doc_id, payload)

    def list_parceiros(self, owner_id: str) -> list[dict[str, Any]]:
        return [
            dict(r)
            for r in self._tbl("parceiro").values()
            if r.get("owner_id") == owner_id
        ]

    def list_produtos(self, owner_id: str) -> list[dict[str, Any]]:
        produtos = [
            dict(r)
            for r in self._tbl("produto").values()
            if r.get("owner_id") == owner_id
        ]
        produtos.sort(key=lambda r: str(r.get("nome") or "").lower())
        return produtos

    def upsert_produto(
        self, owner_id: str, nome: str, unidade: str
    ) -> dict[str, Any]:
        nome_limpo = " ".join(nome.split()).strip()
        doc_id = build_appwrite_id(f"produto_{owner_id}_{normalizar_nome(nome_limpo)}")
        payload = {
            "owner_id": owner_id,
            "nome": nome_limpo,
            "unidade": unidade,
        }
        if doc_id in self._tbl("produto"):
            return self.update_record("produto", doc_id, payload)
        return self.create_record("produto", doc_id, payload)

    def get_viagem_aberta(self, owner_id: str) -> dict[str, Any] | None:
        for r in reversed(list(self._tbl("viagem").values())):
            if r.get("owner_id") == owner_id and r.get("status") == "aberta":
                return dict(r)
        return None

    def get_ultima_viagem_encerrada(self, owner_id: str) -> dict[str, Any] | None:
        encerradas = [
            (idx, r)
            for idx, r in enumerate(self._tbl("viagem").values())
            if r.get("owner_id") == owner_id and r.get("status") == "encerrada"
        ]
        if not encerradas:
            return None
        _, latest = max(
            encerradas,
            key=lambda item: (
                str(item[1].get("$updatedAt") or ""),
                str(item[1].get("$createdAt") or ""),
                item[0],
            ),
        )
        return dict(latest)

    def list_viagens_abertas(self) -> list[dict[str, Any]]:
        return [
            dict(r)
            for r in self._tbl("viagem").values()
            if r.get("status") == "aberta"
        ]

    def list_viagens(self, owner_id: str) -> list[dict[str, Any]]:
        viagens = [
            dict(r)
            for r in self._tbl("viagem").values()
            if r.get("owner_id") == owner_id
        ]
        viagens.sort(
            key=lambda r: (str(r.get("data", "")), str(r.get("$createdAt", ""))),
            reverse=True,
        )
        return viagens

    def get_parametros(self, owner_id: str) -> dict[str, Any] | None:
        doc_id = build_appwrite_id(f"parametros_{owner_id}")
        found = self.get_record("parametros", doc_id)
        if found is not None:
            return found
        for r in self._tbl("parametros").values():
            if r.get("owner_id") == owner_id:
                return dict(r)
        return None

    def upsert_parametros(
        self,
        owner_id: str,
        preco_venda_esperado_centavos: int,
        custo_rota_centavos: int,
        perda_min_bps: int,
        perda_max_bps: int,
    ) -> dict[str, Any]:
        doc_id = build_appwrite_id(f"parametros_{owner_id}")
        payload = {
            "owner_id": owner_id,
            "preco_venda_esperado_centavos": preco_venda_esperado_centavos,
            "custo_rota_centavos": custo_rota_centavos,
            "perda_min_bps": perda_min_bps,
            "perda_max_bps": perda_max_bps,
        }
        if doc_id in self._tbl("parametros"):
            return self.update_record("parametros", doc_id, payload)
        return self.create_record("parametros", doc_id, payload)

    def list_lancamentos(
        self,
        table: str,
        owner_id: str,
        viagem_id: str | None = None,
        status: str | None = None,
        created_after: str | None = None,
        limit: int | None = None,
    ) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for r in self._tbl(table).values():
            if r.get("owner_id") != owner_id:
                continue
            if viagem_id is not None and r.get("viagem_id") != viagem_id:
                continue
            if status is not None and r.get("status") != status:
                continue
            if created_after is not None and str(r.get("$createdAt", "")) < created_after:
                continue
            out.append(dict(r))
        if limit is not None:
            return out[:limit]
        return out


class FakeEvolutionClient:
    """Fake da Evolution API registrando mensagens enviadas e servindo áudio."""

    def __init__(self, audio_bytes: bytes = b"OGG_AUDIO_DATA", mime_type: str = "audio/ogg") -> None:
        self.sent_messages: list[tuple[str, str]] = []
        self.downloaded_ids: list[str] = []
        self._audio_bytes = audio_bytes
        self._mime_type = mime_type

    def send_text(self, number: str, text: str) -> dict[str, Any]:
        self.sent_messages.append((number, text))
        return {"status": "sent", "number": number}

    def get_base64_from_media_message(
        self,
        message_id: str,
        remote_jid: str | None = None,
        from_me: bool = False,
        convert_to_mp4: bool = False,
    ) -> MediaDownload:
        self.downloaded_ids.append(message_id)
        return MediaDownload(data=self._audio_bytes, mime_type=self._mime_type)
