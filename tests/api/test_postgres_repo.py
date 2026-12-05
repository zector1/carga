"""Testes unitários de PostgresRepo e ensure_database_exists (sem Postgres em rede)."""

from __future__ import annotations

import subprocess
import sys
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any

import psycopg
import pytest
from psycopg import errors as pg_errors
from psycopg import sql

import api
from api import PostgresRepo, ensure_database_exists
from functions.common.appwrite_repo import ConflictError
from functions.common.ids import build_appwrite_id


class FakeCursor:
    """Cursor falso que registra SQL renderizado e devolve respostas programadas."""

    def __init__(self, state: dict[str, Any]) -> None:
        self.state = state

    def __enter__(self) -> FakeCursor:
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        return None

    def execute(self, query: Any, params: Any = None) -> None:
        rendered = (
            query.as_string(None)
            if isinstance(query, sql.Composable)
            else str(query)
        )
        self.state["executed"].append((rendered, list(params) if params is not None else None))

        side_effect = self.state.get("side_effect")
        if side_effect is not None:
            if callable(side_effect):
                side_effect(rendered, params)
            else:
                raise side_effect

    def fetchone(self) -> Any:
        results = self.state["fetchone_queue"]
        return results.pop(0) if results else None

    def fetchall(self) -> list[Any]:
        results = self.state["fetchall_queue"]
        return results.pop(0) if results else []


class FakeConnection:
    def __init__(self, state: dict[str, Any]) -> None:
        self.state = state

    def __enter__(self) -> FakeConnection:
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        return None

    def cursor(self) -> FakeCursor:
        return FakeCursor(self.state)


class FakePool:
    def __init__(self) -> None:
        self.state: dict[str, Any] = {
            "executed": [],
            "fetchone_queue": [],
            "fetchall_queue": [],
            "side_effect": None,
        }
        self.closed = False

    @contextmanager
    def connection(self):
        yield FakeConnection(self.state)

    def close(self) -> None:
        self.closed = True


def _make_repo(dispatcher: Any = None) -> tuple[PostgresRepo, FakePool]:
    pool = FakePool()
    repo = PostgresRepo(
        "postgresql://user:pass@localhost:5432/carga",
        dispatcher=dispatcher,
        pool=pool,
    )
    return repo, pool


def test_api_package_exports_sem_puxar_app() -> None:
    assert api.PostgresRepo is PostgresRepo
    assert api.ensure_database_exists is ensure_database_exists

    proc = subprocess.run(
        [
            sys.executable,
            "-c",
            "import api, sys; assert hasattr(api, 'PostgresRepo'); assert hasattr(api, 'ensure_database_exists'); assert 'api.app' not in sys.modules",
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stderr


def test_rejeita_tabela_e_coluna_fora_da_whitelist() -> None:
    repo, pool = _make_repo()

    with pytest.raises(ValueError, match="Tabela não permitida"):
        repo.create_record("estoque", "id1", {"owner_id": "5511"})

    with pytest.raises(ValueError, match="Tabela não permitida"):
        repo.get_record("usuarios; DROP TABLE viagem", "id1")

    with pytest.raises(ValueError, match="Tabela não permitida"):
        repo.list_lancamentos("tabela_invalida", "5511")

    with pytest.raises(ValueError, match="Coluna não permitida"):
        repo.create_record("compra", "c1", {"owner_id": "5511", "campo_x": 1})

    with pytest.raises(ValueError, match="Coluna não permitida"):
        repo.update_record("compra", "c1", {"campo_x": 1})

    with pytest.raises(ValueError, match="não pode ser atualizada"):
        repo.update_record("compra", "c1", {"id": "outro"})

    assert pool.state["executed"] == []


def test_normalizacao_de_row_timestamps_e_inteiros_estritos() -> None:
    repo, pool = _make_repo()
    ts_created = datetime(2026, 12, 4, 18, 0, 0, tzinfo=timezone.utc)
    ts_updated = datetime(2026, 12, 4, 18, 5, 0, tzinfo=timezone.utc)

    pool.state["fetchone_queue"].append(
        {
            "id": "venda_1",
            "owner_id": "5511999998888",
            "viagem_id": "v1",
            "parceiro_id": "p1",
            "quantidade": 120,
            "preco_unit_centavos": 5500,
            "valor_pago_centavos": 0,
            "vencimento": None,
            "status": "pendente",
            "created_at": ts_created,
            "updated_at": ts_updated,
        }
    )

    row = repo.get_record("venda", "venda_1")
    assert row is not None
    assert row["$id"] == "venda_1"
    assert "id" not in row
    assert row["$createdAt"] == ts_created.isoformat()
    assert row["$updatedAt"] == ts_updated.isoformat()
    assert "created_at" not in row
    assert "updated_at" not in row
    assert type(row["quantidade"]) is int and row["quantidade"] == 120
    assert type(row["preco_unit_centavos"]) is int and row["preco_unit_centavos"] == 5500


def test_create_record_converte_unique_violation_em_conflict_error() -> None:
    repo, pool = _make_repo()
    pool.state["side_effect"] = pg_errors.UniqueViolation("duplicate key")

    with pytest.raises(ConflictError):
        repo.create_record(
            "viagem",
            "v1",
            {"owner_id": "5511", "data": "2026-12-04", "origem": "CEASA", "status": "aberta"},
        )


def test_create_record_idempotent_retorna_inserido_ou_busca_existente() -> None:
    repo, pool = _make_repo()
    ts = datetime(2026, 12, 4, 19, 0, 0, tzinfo=timezone.utc)

    # Caso 1: inserido com sucesso
    pool.state["fetchone_queue"].append(
        {
            "id": "g1",
            "owner_id": "5511",
            "viagem_id": "v1",
            "categoria": "diesel",
            "valor_centavos": 30000,
            "comprovante_file_id": None,
            "status": "pendente",
            "created_at": ts,
            "updated_at": ts,
        }
    )
    created = repo.create_record_idempotent(
        "gasto",
        "g1",
        {"owner_id": "5511", "viagem_id": "v1", "categoria": "diesel", "valor_centavos": 30000, "status": "pendente"},
    )
    assert created["$id"] == "g1"
    assert "ON CONFLICT" in pool.state["executed"][0][0]
    assert "DO NOTHING RETURNING *" in pool.state["executed"][0][0]

    # Caso 2: conflito -> ON CONFLICT retorna None, busca com get_record
    pool.state["executed"].clear()
    pool.state["fetchone_queue"].extend(
        [
            None,
            {
                "id": "g1",
                "owner_id": "5511",
                "viagem_id": "v1",
                "categoria": "diesel",
                "valor_centavos": 30000,
                "comprovante_file_id": None,
                "status": "confirmado",
                "created_at": ts,
                "updated_at": ts,
            },
        ]
    )
    existing = repo.create_record_idempotent(
        "gasto",
        "g1",
        {"owner_id": "5511", "viagem_id": "v1", "categoria": "diesel", "valor_centavos": 30000, "status": "pendente"},
    )
    assert existing["$id"] == "g1"
    assert existing["status"] == "confirmado"
    assert len(pool.state["executed"]) == 2
    assert "SELECT * FROM" in pool.state["executed"][1][0]


def test_create_mensagem_idempotente_e_converte_recebida_em() -> None:
    repo, pool = _make_repo()
    ts_rec = datetime(2026, 12, 4, 19, 10, 0, tzinfo=timezone.utc)
    pool.state["fetchone_queue"].extend(
        [
            {
                "id": "msg1",
                "owner_id": "5511",
                "recebida_em": ts_rec,
                "created_at": ts_rec,
                "updated_at": ts_rec,
            },
            None,
        ]
    )

    ok1, doc1 = repo.create_mensagem("msg1", "5511", "2026-12-04T19:10:00+00:00")
    assert ok1 is True
    assert doc1 is not None
    assert doc1["$id"] == "msg1"
    assert doc1["recebida_em"] == ts_rec.isoformat()
    assert "ON CONFLICT" in pool.state["executed"][0][0]

    ok2, doc2 = repo.create_mensagem("msg1", "5511", "2026-12-04T19:10:00+00:00")
    assert ok2 is False
    assert doc2 is None


def test_update_record_renova_updated_at_e_lanca_keyerror_quando_ausente() -> None:
    repo, pool = _make_repo()
    ts = datetime(2026, 12, 4, 19, 15, 0, tzinfo=timezone.utc)
    pool.state["fetchone_queue"].extend(
        [
            {
                "id": "c1",
                "owner_id": "5511",
                "status": "confirmado",
                "created_at": ts,
                "updated_at": ts,
            },
            None,
        ]
    )

    updated = repo.update_record("compra", "c1", {"status": "confirmado"})
    assert updated["status"] == "confirmado"
    sql_str, params = pool.state["executed"][0]
    assert "UPDATE" in sql_str
    assert '"updated_at" = NOW()' in sql_str
    assert params == ["confirmado", "c1"]

    with pytest.raises(KeyError):
        repo.update_record("compra", "inexistente", {"status": "cancelado"})


def test_get_conversa_e_upsert_conversa() -> None:
    repo, pool = _make_repo()
    owner_id = "5511999998888"
    expected_id = build_appwrite_id(f"conversa_{owner_id}")
    ts = datetime(2026, 12, 4, 19, 20, 0, tzinfo=timezone.utc)

    # get_conversa fallback por owner_id quando ID determinístico não encontrado
    pool.state["fetchone_queue"].extend(
        [
            None,
            {
                "id": "conv_legacy",
                "owner_id": owner_id,
                "estado": "ociosa",
                "ultimo_lancamento_raw_id": None,
                "atualizado_em": ts,
                "created_at": ts,
                "updated_at": ts,
            },
        ]
    )
    conv = repo.get_conversa(owner_id)
    assert conv is not None
    assert conv["$id"] == "conv_legacy"
    assert conv["atualizado_em"] == ts.isoformat()
    assert pool.state["executed"][0][1] == [expected_id]
    assert "WHERE" in pool.state["executed"][1][0] and pool.state["executed"][1][1] == [owner_id]

    # upsert_conversa
    pool.state["executed"].clear()
    pool.state["fetchone_queue"].append(
        {
            "id": expected_id,
            "owner_id": owner_id,
            "estado": "aguardando_confirmacao",
            "ultimo_lancamento_raw_id": "raw_1",
            "atualizado_em": ts,
            "created_at": ts,
            "updated_at": ts,
        }
    )
    upserted = repo.upsert_conversa(
        owner_id=owner_id,
        estado="aguardando_confirmacao",
        ultimo_lancamento_raw_id="raw_1",
        atualizado_em=ts.isoformat(),
    )
    assert upserted["$id"] == expected_id
    assert upserted["estado"] == "aguardando_confirmacao"
    upsert_sql, upsert_params = pool.state["executed"][0]
    assert "ON CONFLICT" in upsert_sql
    assert "DO UPDATE SET" in upsert_sql
    assert '"updated_at" = NOW()' in upsert_sql
    assert upsert_params == [
        expected_id,
        owner_id,
        "aguardando_confirmacao",
        "raw_1",
        ts.isoformat(),
    ]


def test_list_parceiros_viagens_e_list_lancamentos_com_created_after() -> None:
    repo, pool = _make_repo()
    ts = datetime(2026, 12, 4, 20, 0, 0, tzinfo=timezone.utc)

    pool.state["fetchall_queue"].append(
        [{"id": "p1", "owner_id": "5511", "tipo": "cliente", "nome": "João", "apelidos": ["Jão"], "created_at": ts, "updated_at": ts}]
    )
    parceiros = repo.list_parceiros("5511")
    assert len(parceiros) == 1
    assert parceiros[0]["$id"] == "p1"
    assert "LIMIT 200" in pool.state["executed"][-1][0]

    pool.state["fetchone_queue"].append(
        {
            "id": "v1",
            "owner_id": "5511",
            "data": "2026-12-04",
            "origem": "CEASA",
            "produto": "tomate",
            "unidade": "caixa",
            "status": "aberta",
            "created_at": ts,
            "updated_at": ts,
        }
    )
    viagem = repo.get_viagem_aberta("5511")
    assert viagem is not None and viagem["$id"] == "v1"
    assert viagem["produto"] == "tomate"
    assert viagem["unidade"] == "caixa"
    sql_aberta = pool.state["executed"][-1][0]
    assert "status" in sql_aberta
    assert 'ORDER BY "created_at" DESC LIMIT 1' in sql_aberta

    pool.state["fetchone_queue"].extend(
        [
            {
                "id": "v0",
                "owner_id": "5511",
                "data": "2026-12-03",
                "origem": "CEASA",
                "produto": "cebola",
                "unidade": "saco",
                "status": "encerrada",
                "created_at": ts,
                "updated_at": ts,
            },
            None,
        ]
    )
    ultima = repo.get_ultima_viagem_encerrada("5511")
    assert ultima is not None and ultima["$id"] == "v0"
    sql_encerrada, params_encerrada = pool.state["executed"][-1]
    assert "'encerrada'" in sql_encerrada
    assert 'ORDER BY "updated_at" DESC, "created_at" DESC LIMIT 1' in sql_encerrada
    assert params_encerrada == ["5511"]
    assert repo.get_ultima_viagem_encerrada("5599") is None

    pool.state["fetchall_queue"].append(
        [{"id": "v1", "owner_id": "5511", "status": "aberta", "created_at": ts, "updated_at": ts}]
    )
    abertas = repo.list_viagens_abertas()
    assert len(abertas) == 1
    assert "LIMIT 100" in pool.state["executed"][-1][0]

    pool.state["fetchall_queue"].append(
        [
            {
                "id": "c1",
                "owner_id": "5511",
                "viagem_id": "v1",
                "parceiro_id": "p1",
                "quantidade": 50,
                "preco_unit_centavos": 4000,
                "status": "confirmado",
                "created_at": ts,
                "updated_at": ts,
            }
        ]
    )
    lancs = repo.list_lancamentos(
        "compra",
        "5511",
        viagem_id="v1",
        status="confirmado",
        created_after="2026-12-04T03:00:00+00:00",
    )
    assert len(lancs) == 1
    assert lancs[0]["$id"] == "c1"
    sql_lanc, params_lanc = pool.state["executed"][-1]
    assert '"created_at" >= %s::timestamptz' in sql_lanc
    assert 'ORDER BY "created_at" ASC' in sql_lanc
    assert "LIMIT" not in sql_lanc
    assert params_lanc == [
        "5511",
        "v1",
        "confirmado",
        "2026-12-04T03:00:00+00:00",
    ]

    pool.state["fetchall_queue"].append([])
    repo.list_lancamentos("compra", "5511", limit=25)
    sql_lanc_lim, params_lanc_lim = pool.state["executed"][-1]
    assert 'ORDER BY "created_at" ASC LIMIT %s' in sql_lanc_lim
    assert params_lanc_lim == ["5511", 25]


def test_trigger_processar_ping_ensure_schema_e_close(tmp_path: Any) -> None:
    dispatched: list[tuple[str, dict[str, Any]]] = []

    def dispatcher(fn_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        dispatched.append((fn_id, payload))
        return {"queued": True}

    repo, pool = _make_repo(dispatcher=dispatcher)
    res = repo.trigger_processar("processar", {"owner_id": "5511"})
    assert res == {"queued": True}
    assert dispatched == [("processar", {"owner_id": "5511"})]

    repo_sem_disp, _ = _make_repo(dispatcher=None)
    with pytest.raises(RuntimeError):
        repo_sem_disp.trigger_processar("processar", {})

    pool.state["fetchone_queue"].append({"ok": 1})
    assert repo.ping() is True

    fake_schema = tmp_path / "schema.sql"
    fake_schema.write_text("CREATE TABLE IF NOT EXISTS t (id TEXT PRIMARY KEY);", encoding="utf-8")
    repo.ensure_schema(fake_schema)
    assert "CREATE TABLE IF NOT EXISTS t" in pool.state["executed"][-1][0]

    repo.close()
    assert pool.closed is True


def test_ensure_database_exists_cria_quando_ausente_e_ignora_existente(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple[str, str, Any]] = []
    fetchone_results: list[Any] = [None, (1,)]

    class MockCur:
        def __init__(self, url: str) -> None:
            self.url = url

        def __enter__(self) -> MockCur:
            return self

        def __exit__(self, *args: Any) -> None:
            return None

        def execute(self, query: Any, params: Any = None) -> None:
            q_str = query.as_string(None) if isinstance(query, sql.Composable) else str(query)
            calls.append((self.url, q_str, params))

        def fetchone(self) -> Any:
            return fetchone_results.pop(0)

    class MockConn:
        def __init__(self, url: str) -> None:
            self.url = url

        def __enter__(self) -> MockConn:
            return self

        def __exit__(self, *args: Any) -> None:
            return None

        def cursor(self) -> MockCur:
            return MockCur(self.url)

    def fake_connect(url: str, autocommit: bool = False) -> MockConn:
        assert autocommit is True
        return MockConn(url)

    monkeypatch.setattr(psycopg, "connect", fake_connect)

    ensure_database_exists("postgresql://postgres:pwd@db:5432/carga_prod")
    assert calls[0][0] == "postgresql://postgres:pwd@db:5432/postgres"
    assert calls[0][2] == ("carga_prod",)
    assert calls[1][1] == 'CREATE DATABASE "carga_prod"'

    calls.clear()
    ensure_database_exists("postgresql://postgres:pwd@db:5432/carga_prod")
    assert len(calls) == 1

    with pytest.raises(ValueError, match="nome do banco"):
        ensure_database_exists("postgresql://postgres:pwd@db:5432/")


def test_owner_lock_adquire_e_libera_advisory_lock_mesmo_em_erro() -> None:
    repo, pool = _make_repo()

    with repo.owner_lock("5511999998888"):
        assert len(pool.state["executed"]) == 1
        assert pool.state["executed"][0] == (
            "SELECT pg_advisory_lock(hashtext(%s))",
            ["5511999998888"],
        )

    assert len(pool.state["executed"]) == 2
    assert pool.state["executed"][1] == (
        "SELECT pg_advisory_unlock(hashtext(%s))",
        ["5511999998888"],
    )

    pool.state["executed"].clear()
    with pytest.raises(RuntimeError, match="boom"):
        with repo.owner_lock("5511777776666"):
            raise RuntimeError("boom")

    assert pool.state["executed"] == [
        ("SELECT pg_advisory_lock(hashtext(%s))", ["5511777776666"]),
        ("SELECT pg_advisory_unlock(hashtext(%s))", ["5511777776666"]),
    ]


def test_create_record_aceita_viagem_produto_unidade_e_pagamento_parceiro_id() -> None:
    repo, pool = _make_repo()
    ts = datetime(2026, 12, 4, 21, 0, 0, tzinfo=timezone.utc)

    pool.state["fetchone_queue"].extend(
        [
            {
                "id": "v_prod",
                "owner_id": "5511",
                "data": "2026-12-04",
                "origem": "CEASA",
                "produto": "banana",
                "unidade": "caixa",
                "status": "aberta",
                "created_at": ts,
                "updated_at": ts,
            },
            {
                "id": "pag_1",
                "owner_id": "5511",
                "venda_id": None,
                "parceiro_id": "cli_1",
                "valor_centavos": 25000,
                "data": "2026-12-04",
                "origem": "pix",
                "status": "pendente",
                "created_at": ts,
                "updated_at": ts,
            },
        ]
    )

    viagem = repo.create_record(
        "viagem",
        "v_prod",
        {
            "owner_id": "5511",
            "data": "2026-12-04",
            "origem": "CEASA",
            "produto": "banana",
            "unidade": "caixa",
            "status": "aberta",
        },
    )
    assert viagem["produto"] == "banana"
    assert viagem["unidade"] == "caixa"
    assert '"produto"' in pool.state["executed"][0][0]
    assert '"unidade"' in pool.state["executed"][0][0]

    pagamento = repo.create_record(
        "pagamento",
        "pag_1",
        {
            "owner_id": "5511",
            "parceiro_id": "cli_1",
            "valor_centavos": 25000,
            "data": "2026-12-04",
            "origem": "pix",
            "status": "pendente",
        },
    )
    assert pagamento["parceiro_id"] == "cli_1"
    assert '"parceiro_id"' in pool.state["executed"][1][0]


def test_create_record_aceita_compra_origem_e_perda_origem_valor_centavos() -> None:
    repo, pool = _make_repo()
    ts = datetime(2026, 12, 5, 22, 0, 0, tzinfo=timezone.utc)

    pool.state["fetchone_queue"].extend(
        [
            {
                "id": "comp_transf_1",
                "owner_id": "5511",
                "viagem_id": "v2",
                "parceiro_id": None,
                "quantidade": 84,
                "preco_unit_centavos": 4300,
                "origem": "transferencia",
                "status": "confirmado",
                "created_at": ts,
                "updated_at": ts,
            },
            {
                "id": "perda_transf_1",
                "owner_id": "5511",
                "viagem_id": "v1",
                "quantidade": 84,
                "motivo": "Transferência para nova viagem",
                "origem": "transferencia",
                "valor_centavos": 361200,
                "status": "confirmado",
                "created_at": ts,
                "updated_at": ts,
            },
        ]
    )

    compra = repo.create_record(
        "compra",
        "comp_transf_1",
        {
            "owner_id": "5511",
            "viagem_id": "v2",
            "quantidade": 84,
            "preco_unit_centavos": 4300,
            "origem": "transferencia",
            "status": "confirmado",
        },
    )
    assert compra["$id"] == "comp_transf_1"
    assert compra["origem"] == "transferencia"
    compra_sql, compra_params = pool.state["executed"][0]
    assert '"origem"' in compra_sql
    assert "transferencia" in compra_params

    perda = repo.create_record(
        "perda",
        "perda_transf_1",
        {
            "owner_id": "5511",
            "viagem_id": "v1",
            "quantidade": 84,
            "motivo": "Transferência para nova viagem",
            "origem": "transferencia",
            "valor_centavos": 361200,
            "status": "confirmado",
        },
    )
    assert perda["$id"] == "perda_transf_1"
    assert perda["origem"] == "transferencia"
    assert type(perda["valor_centavos"]) is int
    assert perda["valor_centavos"] == 361200
    perda_sql, perda_params = pool.state["executed"][1]
    assert '"origem"' in perda_sql
    assert '"valor_centavos"' in perda_sql
    assert "transferencia" in perda_params
    assert 361200 in perda_params
