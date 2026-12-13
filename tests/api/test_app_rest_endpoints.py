"""Testes dos endpoints REST `/api/v1/*` e novos métodos de repositório."""

from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any

from fastapi.testclient import TestClient

from api.app import Settings, create_app
from api.postgres_repo import PostgresRepo
from domain.entidades import CANCELADO, CONFIRMADO, PENDENTE
from functions.common.ids import build_appwrite_id
from tests.functions.fakes import FakeEvolutionClient, InMemoryRepo


class ApiInMemoryRepo(InMemoryRepo):
    """Subclasse de ``InMemoryRepo`` com ``ping()`` para o App."""

    def __init__(self, ping_ok: bool = True) -> None:
        super().__init__()
        self.ping_ok = ping_ok

    def ping(self) -> bool:
        return self.ping_ok


class _DummyGemini:
    pass


def _make_settings(**overrides: object) -> Settings:
    defaults: dict[str, object] = {
        "database_url": "postgresql://user:pass@localhost:5432/carga",
        "webhook_token": "webhook-secret",
        "app_api_token": "app-secret",
        "cors_origins": "",
        "allowed_numbers": "5511999999999,5511888888888",
        "evolution_api_url": "http://evolution:8080",
        "evolution_api_key": "evo-key",
        "evolution_instance": "carga",
        "gemini_api_key": "gem-key",
        "gemini_model": "gemini-3.5-flash-lite",
        "enable_scheduler": False,
    }
    defaults.update(overrides)
    return Settings(**defaults)  # type: ignore[arg-type]


def _make_client(
    repo: ApiInMemoryRepo | None = None, **settings_overrides: object
) -> tuple[TestClient, ApiInMemoryRepo]:
    app_repo = repo or ApiInMemoryRepo()
    app = create_app(
        repo=app_repo,
        evolution=FakeEvolutionClient(),
        gemini=_DummyGemini(),
        settings=_make_settings(**settings_overrides),
        enable_scheduler=False,
    )
    return TestClient(app), app_repo


def test_auth_headers_fallback_e_401_403_400() -> None:
    client, _ = _make_client()
    with client:
        # Sem token -> 401
        r_missing = client.get("/api/v1/parametros")
        assert r_missing.status_code == 401
        assert r_missing.json() == {"ok": False, "error": "unauthorized"}

        # Token errado -> 401
        r_wrong = client.get(
            "/api/v1/parametros",
            headers={"Authorization": "Bearer errado"},
        )
        assert r_wrong.status_code == 401
        assert r_wrong.json() == {"ok": False, "error": "unauthorized"}

        # Aceita Bearer, X-Api-Token e X-Webhook-Token com app_api_token
        for headers in (
            {"Authorization": "Bearer app-secret"},
            {"X-Api-Token": "app-secret"},
            {"X-Webhook-Token": "app-secret"},
        ):
            resp = client.get("/api/v1/parametros", headers=headers)
            assert resp.status_code == 200
            assert resp.json()["owner_id"] == "5511999999999"

        # X-Owner-Id fora da whitelist -> 403
        r_forbidden = client.get(
            "/api/v1/parametros",
            headers={
                "Authorization": "Bearer app-secret",
                "X-Owner-Id": "5511777777777",
            },
        )
        assert r_forbidden.status_code == 403
        assert r_forbidden.json() == {"ok": False, "error": "forbidden_owner"}

        # X-Owner-Id normalizado (JID / pontuação) na whitelist -> 200
        r_jid = client.get(
            "/api/v1/parametros",
            headers={
                "Authorization": "Bearer app-secret",
                "X-Owner-Id": "5511888888888@s.whatsapp.net",
            },
        )
        assert r_jid.status_code == 200
        assert r_jid.json()["owner_id"] == "5511888888888"

    # Fallback para webhook_token quando app_api_token está vazio
    client_fb, _ = _make_client(app_api_token="")
    with client_fb:
        r_ok = client_fb.get(
            "/api/v1/parametros",
            headers={"X-Api-Token": "webhook-secret"},
        )
        assert r_ok.status_code == 200

    # allowed_numbers vazio + sem X-Owner-Id -> 400; com X-Owner-Id -> 200
    client_no_allow, _ = _make_client(allowed_numbers="")
    with client_no_allow:
        r_400 = client_no_allow.get(
            "/api/v1/parametros",
            headers={"Authorization": "Bearer app-secret"},
        )
        assert r_400.status_code == 400
        assert r_400.json()["ok"] is False

        r_custom = client_no_allow.get(
            "/api/v1/parametros",
            headers={
                "Authorization": "Bearer app-secret",
                "X-Owner-Id": "owner-custom",
            },
        )
        assert r_custom.status_code == 200
        assert r_custom.json()["owner_id"] == "owner-custom"


def test_cors_preflight_localhost_e_cors_origins() -> None:
    client, _ = _make_client(cors_origins="https://app.carga.example")
    with client:
        resp_local = client.options(
            "/api/v1/viagens/atual",
            headers={
                "Origin": "http://localhost:5173",
                "Access-Control-Request-Method": "GET",
                "Access-Control-Request-Headers": "Authorization, X-Owner-Id",
            },
        )
        assert resp_local.status_code == 200
        assert resp_local.headers["access-control-allow-origin"] == "http://localhost:5173"
        allow_methods = resp_local.headers["access-control-allow-methods"]
        for method in ("GET", "POST", "PUT", "OPTIONS"):
            assert method in allow_methods

        resp_extra = client.options(
            "/api/v1/viagens/atual",
            headers={
                "Origin": "https://app.carga.example",
                "Access-Control-Request-Method": "PUT",
                "Access-Control-Request-Headers": "X-Api-Token, Content-Type",
            },
        )
        assert resp_extra.status_code == 200
        assert (
            resp_extra.headers["access-control-allow-origin"]
            == "https://app.carga.example"
        )


def test_get_viagem_atual_vazia_e_populada() -> None:
    client, repo = _make_client()
    headers = {"Authorization": "Bearer app-secret"}
    owner = "5511999999999"

    # Sem viagem aberta, mas com fiado em aberto de venda anterior
    repo.seed(
        "venda",
        "v_ant",
        {
            "owner_id": owner,
            "viagem_id": "viagem-antiga",
            "parceiro_id": "cli-1",
            "quantidade": 5,
            "preco_unit_centavos": 4000,
            "valor_pago_centavos": 5000,
            "status": CONFIRMADO,
            "$createdAt": "2026-12-01T10:00:00+00:00",
        },
    )

    with client:
        resp_empty = client.get("/api/v1/viagens/atual", headers=headers)
        assert resp_empty.status_code == 200
        assert resp_empty.json() == {
            "viagem": None,
            "metricas": None,
            "lancamentos": [],
            "fiado_total_em_aberto_centavos": 15000,
        }

        # Popula viagem aberta + parceiros + lançamentos (incluindo pendente/cancelado ignorados)
        repo.seed(
            "parceiro",
            "forn-1",
            {
                "owner_id": owner,
                "tipo": "fornecedor",
                "nome": "Sitio Boa Vista",
                "nome_normalizado": "sitio boa vista",
                "apelidos": [],
            },
        )
        repo.seed(
            "parceiro",
            "cli-1",
            {
                "owner_id": owner,
                "tipo": "cliente",
                "nome": "Mercado Central",
                "nome_normalizado": "mercado central",
                "apelidos": [],
            },
        )
        repo.seed(
            "viagem",
            "viagem-atual",
            {
                "owner_id": owner,
                "data": "2026-12-05",
                "origem": "CEASA",
                "produto": "banana",
                "unidade": "caixa",
                "status": "aberta",
                "$createdAt": "2026-12-05T08:00:00+00:00",
            },
        )
        repo.seed(
            "compra",
            "comp-1",
            {
                "owner_id": owner,
                "viagem_id": "viagem-atual",
                "parceiro_id": "forn-1",
                "quantidade": 100,
                "preco_unit_centavos": 3000,
                "origem": "normal",
                "status": CONFIRMADO,
                "$createdAt": "2026-12-05T08:30:00+00:00",
            },
        )
        repo.seed(
            "gasto",
            "gast-1",
            {
                "owner_id": owner,
                "viagem_id": "viagem-atual",
                "categoria": "diesel",
                "valor_centavos": 20000,
                "status": CONFIRMADO,
                "$createdAt": "2026-12-05T09:00:00+00:00",
            },
        )
        repo.seed(
            "venda",
            "vend-1",
            {
                "owner_id": owner,
                "viagem_id": "viagem-atual",
                "parceiro_id": "cli-1",
                "quantidade": 40,
                "preco_unit_centavos": 5000,
                "valor_pago_centavos": 100000,
                "status": CONFIRMADO,
                "$createdAt": "2026-12-05T10:00:00+00:00",
            },
        )
        repo.seed(
            "perda",
            "perd-1",
            {
                "owner_id": owner,
                "viagem_id": "viagem-atual",
                "quantidade": 5,
                "motivo": "madura",
                "origem": "normal",
                "valor_centavos": 0,
                "status": CONFIRMADO,
                "$createdAt": "2026-12-05T11:00:00+00:00",
            },
        )
        # Pendente e cancelado não devem entrar nas métricas nem lançamentos
        repo.seed(
            "gasto",
            "gast-pend",
            {
                "owner_id": owner,
                "viagem_id": "viagem-atual",
                "categoria": "pedagio",
                "valor_centavos": 9999,
                "status": PENDENTE,
                "$createdAt": "2026-12-05T11:30:00+00:00",
            },
        )
        repo.seed(
            "compra",
            "comp-canc",
            {
                "owner_id": owner,
                "viagem_id": "viagem-atual",
                "parceiro_id": "forn-1",
                "quantidade": 10,
                "preco_unit_centavos": 1000,
                "origem": "normal",
                "status": CANCELADO,
                "$createdAt": "2026-12-05T11:45:00+00:00",
            },
        )

        resp = client.get("/api/v1/viagens/atual", headers=headers)
        assert resp.status_code == 200
        body = resp.json()
        assert body["viagem"]["id"] == "viagem-atual"
        assert body["viagem"]["produto"] == "banana"

        metricas = body["metricas"]
        assert type(metricas["total_compras_centavos"]) is int
        assert metricas["total_compras_centavos"] == 300000
        assert metricas["total_vendas_centavos"] == 200000
        assert metricas["total_gastos_centavos"] == 20000
        assert metricas["lucro_centavos"] == -120000
        assert metricas["estoque"] == 55
        assert metricas["qtd_comprada"] == 100
        assert metricas["qtd_vendida"] == 40
        assert metricas["qtd_perdida"] == 5
        assert metricas["custo_medio_unit_centavos"] == 3000
        assert metricas["valor_estoque_custo_centavos"] == 165000
        assert metricas["preco_empate_restante_centavos"] == 2182

        lancs = body["lancamentos"]
        assert [l["id"] for l in lancs] == ["comp-1", "gast-1", "vend-1", "perd-1"]
        assert lancs[0]["parceiro_nome"] == "Sitio Boa Vista"
        assert lancs[2]["parceiro_nome"] == "Mercado Central"
        assert lancs[1]["parceiro_nome"] is None

        # Fiado total: 15000 (v_ant) + 100000 (vend-1) = 115000
        assert body["fiado_total_em_aberto_centavos"] == 115000


def test_get_viagens_historico_ordenado() -> None:
    client, repo = _make_client()
    owner = "5511999999999"

    repo.seed(
        "viagem",
        "v-old",
        {
            "owner_id": owner,
            "data": "2026-12-01",
            "origem": "Rota A",
            "status": "encerrada",
            "$createdAt": "2026-12-01T10:00:00+00:00",
        },
    )
    repo.seed(
        "viagem",
        "v-mid",
        {
            "owner_id": owner,
            "data": "2026-12-05",
            "origem": "Rota B1",
            "status": "encerrada",
            "$createdAt": "2026-12-05T07:00:00+00:00",
        },
    )
    repo.seed(
        "viagem",
        "v-new",
        {
            "owner_id": owner,
            "data": "2026-12-05",
            "origem": "Rota B2",
            "status": "aberta",
            "$createdAt": "2026-12-05T09:00:00+00:00",
        },
    )
    repo.seed(
        "viagem",
        "v-outro-owner",
        {
            "owner_id": "5511888888888",
            "data": "2026-12-06",
            "origem": "Outro",
            "status": "aberta",
            "$createdAt": "2026-12-06T09:00:00+00:00",
        },
    )
    repo.seed(
        "compra",
        "c-new",
        {
            "owner_id": owner,
            "viagem_id": "v-new",
            "parceiro_id": "",
            "quantidade": 20,
            "preco_unit_centavos": 1000,
            "status": CONFIRMADO,
        },
    )

    with client:
        resp = client.get(
            "/api/v1/viagens", headers={"Authorization": "Bearer app-secret"}
        )
        assert resp.status_code == 200
        viagens = resp.json()["viagens"]
        assert [v["id"] for v in viagens] == ["v-new", "v-mid", "v-old"]
        assert viagens[0]["resumo"]["total_compras_centavos"] == 20000
        assert viagens[0]["metricas"]["qtd_comprada"] == 20
        assert viagens[2]["resumo"]["estoque"] == 0


def test_get_fiado_enriquecido_e_ordenado() -> None:
    client, repo = _make_client()
    owner = "5511999999999"

    repo.seed(
        "parceiro",
        "cli-a",
        {
            "owner_id": owner,
            "tipo": "cliente",
            "nome": "Ana Frutas",
            "telefone": "5511911111111",
        },
    )
    repo.seed(
        "parceiro",
        "cli-b",
        {
            "owner_id": owner,
            "tipo": "cliente",
            "nome": "Beto Sacolao",
            "telefone": "5511922222222",
        },
    )
    repo.seed(
        "parceiro",
        "cli-c",
        {
            "owner_id": owner,
            "tipo": "cliente",
            "nome": "Carlos Quitanda",
            "telefone": None,
        },
    )

    # Ana: deve 10000 (vendido 20000, pago venda 5000, pag avulso 5000)
    repo.seed(
        "venda",
        "v-a",
        {
            "owner_id": owner,
            "viagem_id": "v1",
            "parceiro_id": "cli-a",
            "quantidade": 4,
            "preco_unit_centavos": 5000,
            "valor_pago_centavos": 5000,
            "status": CONFIRMADO,
        },
    )
    repo.seed(
        "pagamento",
        "p-a",
        {
            "owner_id": owner,
            "venda_id": "",
            "parceiro_id": "cli-a",
            "valor_centavos": 5000,
            "data": "2026-12-05",
            "origem": "pix",
            "status": CONFIRMADO,
        },
    )
    # Beto: deve 25000
    repo.seed(
        "venda",
        "v-b",
        {
            "owner_id": owner,
            "viagem_id": "v1",
            "parceiro_id": "cli-b",
            "quantidade": 5,
            "preco_unit_centavos": 5000,
            "valor_pago_centavos": 0,
            "status": CONFIRMADO,
        },
    )
    # Carlos: deve 10000 (empata com Ana, ordena por nome: Ana < Carlos)
    repo.seed(
        "venda",
        "v-c",
        {
            "owner_id": owner,
            "viagem_id": "v1",
            "parceiro_id": "cli-c",
            "quantidade": 2,
            "preco_unit_centavos": 5000,
            "valor_pago_centavos": 0,
            "status": CONFIRMADO,
        },
    )

    with client:
        resp = client.get(
            "/api/v1/fiado", headers={"Authorization": "Bearer app-secret"}
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["total_em_aberto_centavos"] == 45000
        clientes = body["clientes"]
        assert [c["parceiro_id"] for c in clientes] == ["cli-b", "cli-a", "cli-c"]
        assert clientes[1]["nome"] == "Ana Frutas"
        assert clientes[1]["telefone"] == "5511911111111"
        assert clientes[1]["total_vendido_centavos"] == 20000
        assert clientes[1]["total_pago_na_venda_centavos"] == 5000
        assert clientes[1]["total_pagamentos_centavos"] == 5000
        assert clientes[1]["saldo_devedor_centavos"] == 10000


def test_parceiros_get_e_post() -> None:
    client, _ = _make_client()
    headers = {"Authorization": "Bearer app-secret"}

    with client:
        r_c = client.post(
            "/api/v1/parceiros",
            headers=headers,
            json={
                "tipo": "cliente",
                "nome": "  Zé da Feira  ",
                "apelidos": ["Zé", "Ze Feira"],
                "telefone": "5511933334444",
            },
        )
        assert r_c.status_code == 201
        p_c = r_c.json()["parceiro"]
        assert p_c["nome"] == "Zé da Feira"
        assert p_c["nome_normalizado"] == "ze da feira"
        assert p_c["id"] == build_appwrite_id("parceiro_5511999999999_cliente_ze da feira")

        r_f = client.post(
            "/api/v1/parceiros",
            headers=headers,
            json={"tipo": "fornecedor", "nome": "Agro Sul"},
        )
        assert r_f.status_code == 201

        r_invalido = client.post(
            "/api/v1/parceiros",
            headers=headers,
            json={"tipo": "cliente", "nome": "   "},
        )
        assert r_invalido.status_code == 422

        r_all = client.get("/api/v1/parceiros", headers=headers)
        assert r_all.status_code == 200
        assert [p["nome"] for p in r_all.json()["parceiros"]] == [
            "Agro Sul",
            "Zé da Feira",
        ]

        r_forn = client.get("/api/v1/parceiros?tipo=fornecedor", headers=headers)
        assert r_forn.status_code == 200
        assert [p["nome"] for p in r_forn.json()["parceiros"]] == ["Agro Sul"]


def test_parametros_get_put_e_validacao_strict_int() -> None:
    client, _ = _make_client()
    headers = {"Authorization": "Bearer app-secret"}

    with client:
        r_init = client.get("/api/v1/parametros", headers=headers)
        assert r_init.status_code == 200
        assert r_init.json()["configurado"] is False
        assert r_init.json()["preco_venda_esperado_centavos"] == 0

        r_put = client.put(
            "/api/v1/parametros",
            headers=headers,
            json={
                "preco_venda_esperado_centavos": 5500,
                "custo_rota_centavos": 120000,
                "perda_min_bps": 200,
                "perda_max_bps": 500,
            },
        )
        assert r_put.status_code == 200
        body_put = r_put.json()
        assert body_put["configurado"] is True
        assert body_put["preco_venda_esperado_centavos"] == 5500
        assert body_put["custo_rota_centavos"] == 120000
        assert body_put["perda_min_bps"] == 200
        assert body_put["perda_max_bps"] == 500

        r_get = client.get("/api/v1/parametros", headers=headers)
        assert r_get.status_code == 200
        assert r_get.json()["configurado"] is True
        assert r_get.json()["custo_rota_centavos"] == 120000

        # Rejeita float, bool, negativos, >10000 e min > max
        invalid_payloads = [
            {
                "preco_venda_esperado_centavos": 55.0,
                "custo_rota_centavos": 100,
                "perda_min_bps": 100,
                "perda_max_bps": 200,
            },
            {
                "preco_venda_esperado_centavos": True,
                "custo_rota_centavos": 100,
                "perda_min_bps": 100,
                "perda_max_bps": 200,
            },
            {
                "preco_venda_esperado_centavos": 5500,
                "custo_rota_centavos": -1,
                "perda_min_bps": 100,
                "perda_max_bps": 200,
            },
            {
                "preco_venda_esperado_centavos": 5500,
                "custo_rota_centavos": 100,
                "perda_min_bps": 600,
                "perda_max_bps": 500,
            },
            {
                "preco_venda_esperado_centavos": 5500,
                "custo_rota_centavos": 100,
                "perda_min_bps": 100,
                "perda_max_bps": 10001,
            },
        ]
        for bad in invalid_payloads:
            r_bad = client.put("/api/v1/parametros", headers=headers, json=bad)
            assert r_bad.status_code == 422


def test_post_compras_radar_abre_viagem_cadastra_fornecedor_e_valida_422() -> None:
    client, repo = _make_client()
    headers = {"Authorization": "Bearer app-secret"}
    owner = "5511999999999"

    with client:
        # 1) Compra sem viagem aberta -> abre viagem automaticamente + cria fornecedor
        r1 = client.post(
            "/api/v1/compras",
            headers=headers,
            json={
                "quantidade": 100,
                "preco_unit_centavos": 3200,
                "parceiro_nome": "Fazenda Esperança",
                "produto": "banana",
                "unidade": "caixa",
                "origem_viagem": "Vale do Ribeira",
            },
        )
        assert r1.status_code == 201
        b1 = r1.json()
        assert b1["ok"] is True
        assert b1["viagem"]["status"] == "aberta"
        assert b1["viagem"]["origem"] == "Vale do Ribeira"
        assert b1["viagem"]["produto"] == "banana"
        assert b1["viagem"]["unidade"] == "caixa"
        assert b1["compra"]["status"] == CONFIRMADO
        assert b1["compra"]["origem"] == "normal"
        assert b1["compra"]["parceiro_nome"] == "Fazenda Esperança"
        assert b1["compra"]["valor_total_centavos"] == 320000
        assert b1["metricas"]["estoque"] == 100
        assert b1["metricas"]["total_compras_centavos"] == 320000

        viagem_id = b1["viagem"]["id"]
        fornecedor_id = b1["compra"]["parceiro_id"]
        assert fornecedor_id != ""

        # 2) Segunda compra na mesma viagem com variação no nome reutiliza o mesmo fornecedor
        r2 = client.post(
            "/api/v1/compras",
            headers=headers,
            json={
                "quantidade": 50,
                "preco_unit_centavos": 3400,
                "parceiro_nome": "fazenda esperanca",
            },
        )
        assert r2.status_code == 201
        b2 = r2.json()
        assert b2["viagem"]["id"] == viagem_id
        assert b2["compra"]["parceiro_id"] == fornecedor_id
        assert b2["metricas"]["estoque"] == 150
        assert b2["metricas"]["qtd_comprada"] == 150
        assert b2["metricas"]["total_compras_centavos"] == 490000
        assert len(repo.list_parceiros(owner)) == 1

        # 3) Compra em viagem aberta sem produto/unidade preenche a viagem via update_record
        repo.update_record("viagem", viagem_id, {"produto": None, "unidade": None})
        r3 = client.post(
            "/api/v1/compras",
            headers=headers,
            json={
                "quantidade": 10,
                "preco_unit_centavos": 3000,
                "parceiro_id": fornecedor_id,
                "produto": "tomate",
                "unidade": "kg",
            },
        )
        assert r3.status_code == 201
        assert r3.json()["viagem"]["produto"] == "tomate"
        assert r3.json()["viagem"]["unidade"] == "kg"

        # 4) parceiro_id inexistente ou de outro owner -> 404
        r_404 = client.post(
            "/api/v1/compras",
            headers=headers,
            json={
                "quantidade": 10,
                "preco_unit_centavos": 1000,
                "parceiro_id": "forn-inexistente",
            },
        )
        assert r_404.status_code == 404
        assert r_404.json() == {"ok": False, "error": "parceiro_not_found"}

        # 5) Rejeita float, bool e quantidade <= 0 com 422
        for bad in (
            {"quantidade": 10.0, "preco_unit_centavos": 1000},
            {"quantidade": True, "preco_unit_centavos": 1000},
            {"quantidade": 0, "preco_unit_centavos": 1000},
            {"quantidade": -5, "preco_unit_centavos": 1000},
            {"quantidade": 10, "preco_unit_centavos": 12.5},
            {"quantidade": 10, "preco_unit_centavos": False},
        ):
            r_bad = client.post("/api/v1/compras", headers=headers, json=bad)
            assert r_bad.status_code == 422


class _FakeCursor:
    def __init__(self, state: dict[str, Any]) -> None:
        self.state = state

    def __enter__(self) -> _FakeCursor:
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        return None

    def execute(self, query: Any, params: Any = None) -> None:
        rendered = query.as_string(None) if hasattr(query, "as_string") else str(query)
        self.state["executed"].append(
            (rendered, list(params) if params is not None else None)
        )

    def fetchone(self) -> Any:
        q = self.state["fetchone_queue"]
        return q.pop(0) if q else None

    def fetchall(self) -> list[Any]:
        q = self.state["fetchall_queue"]
        return q.pop(0) if q else []


class _FakeConn:
    def __init__(self, state: dict[str, Any]) -> None:
        self.state = state

    def __enter__(self) -> _FakeConn:
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        return None

    def cursor(self) -> _FakeCursor:
        return _FakeCursor(self.state)


class _FakePool:
    def __init__(self) -> None:
        self.state: dict[str, Any] = {
            "executed": [],
            "fetchone_queue": [],
            "fetchall_queue": [],
        }

    @contextmanager
    def connection(self):
        yield _FakeConn(self.state)


def test_postgres_repo_list_viagens_get_e_upsert_parametros() -> None:
    pool = _FakePool()
    repo = PostgresRepo("postgresql://u:p@localhost:5432/carga", pool=pool)
    ts = datetime(2026, 12, 5, 18, 0, 0, tzinfo=timezone.utc)
    owner = "5511999999999"
    doc_id = build_appwrite_id(f"parametros_{owner}")

    pool.state["fetchall_queue"].append(
        [
            {
                "id": "v2",
                "owner_id": owner,
                "data": "2026-12-05",
                "origem": "CEASA",
                "produto": "banana",
                "unidade": "caixa",
                "status": "aberta",
                "created_at": ts,
                "updated_at": ts,
            }
        ]
    )
    viagens = repo.list_viagens(owner)
    assert len(viagens) == 1
    assert viagens[0]["$id"] == "v2"
    sql_list, params_list = pool.state["executed"][0]
    assert 'ORDER BY "data" DESC, "created_at" DESC' in sql_list
    assert params_list == [owner]

    # get_parametros: miss por doc_id -> fallback por owner_id
    pool.state["fetchone_queue"].extend(
        [
            None,
            {
                "id": "legacy_param",
                "owner_id": owner,
                "preco_venda_esperado_centavos": 5000,
                "custo_rota_centavos": 100000,
                "perda_min_bps": 100,
                "perda_max_bps": 300,
                "created_at": ts,
                "updated_at": ts,
            },
        ]
    )
    param_found = repo.get_parametros(owner)
    assert param_found is not None
    assert param_found["$id"] == "legacy_param"
    assert pool.state["executed"][1][1] == [doc_id]
    assert pool.state["executed"][2][1] == [owner]

    # upsert_parametros
    pool.state["fetchone_queue"].append(
        {
            "id": doc_id,
            "owner_id": owner,
            "preco_venda_esperado_centavos": 6000,
            "custo_rota_centavos": 150000,
            "perda_min_bps": 200,
            "perda_max_bps": 400,
            "created_at": ts,
            "updated_at": ts,
        }
    )
    upserted = repo.upsert_parametros(owner, 6000, 150000, 200, 400)
    assert upserted["$id"] == doc_id
    assert type(upserted["preco_venda_esperado_centavos"]) is int
    assert upserted["preco_venda_esperado_centavos"] == 6000
    sql_upsert, params_upsert = pool.state["executed"][3]
    assert 'ON CONFLICT ("id") DO UPDATE SET' in sql_upsert
    assert '"updated_at" = NOW()' in sql_upsert
    assert params_upsert == [doc_id, owner, 6000, 150000, 200, 400]


def test_post_viagens_auth_e_validacao() -> None:
    client, _repo = _make_client()

    with client:
        unauth = client.post("/api/v1/viagens", json={"origem": "CEASA Recife"})
        assert unauth.status_code == 401

        vazia = client.post(
            "/api/v1/viagens",
            headers={"Authorization": "Bearer app-secret"},
            json={"origem": "   "},
        )
        assert vazia.status_code == 422

        data_invalida = client.post(
            "/api/v1/viagens",
            headers={"Authorization": "Bearer app-secret"},
            json={"origem": "CEASA Recife", "data": "06/12/2026"},
        )
        assert data_invalida.status_code == 422


def test_post_viagens_abre_e_trata_conflito_ou_encerra_anterior() -> None:
    client, _repo = _make_client()
    headers = {"Authorization": "Bearer app-secret"}

    with client:
        criada = client.post(
            "/api/v1/viagens",
            headers=headers,
            json={
                "origem": "  CEASA   Caruaru  ",
                "produto": "  tomate ",
                "unidade": "caixa ",
                "data": "2026-12-06",
            },
        )
        assert criada.status_code == 201
        body = criada.json()
        assert body["ok"] is True
        v1_id = body["viagem"]["id"]
        assert body["viagem"]["origem"] == "CEASA Caruaru"
        assert body["viagem"]["produto"] == "tomate"
        assert body["viagem"]["unidade"] == "caixa"
        assert body["viagem"]["data"] == "2026-12-06"
        assert body["viagem"]["status"] == "aberta"
        assert body["metricas"]["estoque"] == 0
        assert body["metricas"]["lucro_centavos"] == 0

        atual = client.get("/api/v1/viagens/atual", headers=headers)
        assert atual.status_code == 200
        assert atual.json()["viagem"]["id"] == v1_id

        conflito = client.post(
            "/api/v1/viagens",
            headers=headers,
            json={"origem": "CEASA Salvador"},
        )
        assert conflito.status_code == 409
        assert conflito.json()["error"] == "viagem_ja_aberta"

        nova = client.post(
            "/api/v1/viagens",
            headers=headers,
            json={
                "origem": "CEASA Salvador",
                "produto": "manga",
                "encerrar_anterior": True,
            },
        )
        assert nova.status_code == 201
        v2_id = nova.json()["viagem"]["id"]
        assert v2_id != v1_id
        assert nova.json()["viagem"]["status"] == "aberta"

        historico = client.get("/api/v1/viagens", headers=headers)
        assert historico.status_code == 200
        por_id = {v["id"]: v for v in historico.json()["viagens"]}
        assert por_id[v1_id]["status"] == "encerrada"
        assert por_id[v2_id]["status"] == "aberta"


def test_unidade_numerica_rejeitada_e_sanitizada() -> None:
    client, _repo = _make_client()
    headers = {"Authorization": "Bearer app-secret"}

    with client:
        abrir_invalida = client.post(
            "/api/v1/viagens",
            headers=headers,
            json={"origem": "CEASA", "unidade": "8000"},
        )
        assert abrir_invalida.status_code == 422
        assert abrir_invalida.json()["error"] == "unidade_invalida"

        compra_invalida = client.post(
            "/api/v1/compras",
            headers=headers,
            json={
                "quantidade": 8000,
                "preco_unit_centavos": 200,
                "parceiro_nome": "João Silva",
                "produto": "abacaxi",
                "unidade": "8000",
            },
        )
        assert compra_invalida.status_code == 422
        assert compra_invalida.json()["error"] == "unidade_invalida"


def test_get_viagens_inclui_lancamentos_de_compras_e_vendas() -> None:
    client, _repo = _make_client()
    headers = {"Authorization": "Bearer app-secret"}

    with client:
        compra = client.post(
            "/api/v1/compras",
            headers=headers,
            json={
                "quantidade": 100,
                "preco_unit_centavos": 200,
                "parceiro_nome": "Sitio Sol",
                "produto": "abacaxi",
                "unidade": "un",
                "origem_viagem": "CEASA Recife",
            },
        )
        assert compra.status_code == 201

        resp = client.get("/api/v1/viagens", headers=headers)
        assert resp.status_code == 200
        viagens = resp.json()["viagens"]
        assert len(viagens) == 1
        lancs = viagens[0]["lancamentos"]
        assert len(lancs) == 1
        assert lancs[0]["tipo"] == "compra"
        assert lancs[0]["parceiro_nome"] == "Sitio Sol"
        assert lancs[0]["quantidade"] == 100
        assert lancs[0]["preco_unit_centavos"] == 200
        assert lancs[0]["valor_total_centavos"] == 20000


def test_produtos_get_put_validacao_e_heranca_viagem_e_compra() -> None:
    client, _repo = _make_client()
    headers = {"Authorization": "Bearer app-secret"}

    with client:
        # Lista inicial vazia
        vazio = client.get("/api/v1/produtos", headers=headers)
        assert vazio.status_code == 200
        assert vazio.json() == {"produtos": []}

        # Rejeita unidade numérica (422 unidade_invalida), unidade vazia e nome vazio
        un_num = client.put(
            "/api/v1/produtos",
            headers=headers,
            json={"nome": "Tomate", "unidade": "8000"},
        )
        assert un_num.status_code == 422
        assert un_num.json()["error"] == "unidade_invalida"

        un_vazia = client.put(
            "/api/v1/produtos",
            headers=headers,
            json={"nome": "Tomate", "unidade": "   "},
        )
        assert un_vazia.status_code == 422
        assert un_vazia.json()["error"] == "unidade_invalida"

        nome_vazio = client.put(
            "/api/v1/produtos",
            headers=headers,
            json={"nome": "   ", "unidade": "cx"},
        )
        assert nome_vazio.status_code == 422

        # PUT cria e depois atualiza mesmo produto (case/acentos normalizados)
        criado = client.put(
            "/api/v1/produtos",
            headers=headers,
            json={"nome": "  Maçã   Gala ", "unidade": "cx"},
        )
        assert criado.status_code == 200
        assert criado.json()["ok"] is True
        prod_id = criado.json()["produto"]["id"]
        assert criado.json()["produto"]["nome"] == "Maçã Gala"
        assert criado.json()["produto"]["unidade"] == "cx"

        atualizado = client.put(
            "/api/v1/produtos",
            headers=headers,
            json={"nome": "maca gala", "unidade": "kg"},
        )
        assert atualizado.status_code == 200
        assert atualizado.json()["produto"]["id"] == prod_id
        assert atualizado.json()["produto"]["unidade"] == "kg"

        # Abrir viagem com produto + unidade memoriza automaticamente o produto
        v1 = client.post(
            "/api/v1/viagens",
            headers=headers,
            json={"origem": "CEASA Caruaru", "produto": "Tomate", "unidade": "cx"},
        )
        assert v1.status_code == 201
        assert v1.json()["viagem"]["unidade"] == "cx"

        lista = client.get("/api/v1/produtos", headers=headers)
        assert lista.status_code == 200
        por_nome = {p["nome"]: p["unidade"] for p in lista.json()["produtos"]}
        assert por_nome["Tomate"] == "cx"

        # Nova viagem sem unidade informada herda 'cx' de 'Tomate' (case-insensitive)
        v2 = client.post(
            "/api/v1/viagens",
            headers=headers,
            json={
                "origem": "CEASA Salvador",
                "produto": "tomate",
                "encerrar_anterior": True,
            },
        )
        assert v2.status_code == 201
        assert v2.json()["viagem"]["unidade"] == "cx"

        # Fechar compra memoriza unidade do produto e herda em nova viagem quando omitida
        c1 = client.post(
            "/api/v1/compras",
            headers=headers,
            json={
                "quantidade": 50,
                "preco_unit_centavos": 4000,
                "parceiro_nome": "Sitio Verde",
                "produto": "Cebola Roxa",
                "unidade": "sc",
            },
        )
        assert c1.status_code == 201

        # Encerra viagem atual abrindo outra sem produto e depois compra Cebola Roxa sem unidade
        v3 = client.post(
            "/api/v1/viagens",
            headers=headers,
            json={"origem": "CEASA Recife", "encerrar_anterior": True},
        )
        assert v3.status_code == 201
        assert v3.json()["viagem"]["unidade"] is None

        c2 = client.post(
            "/api/v1/compras",
            headers=headers,
            json={
                "quantidade": 20,
                "preco_unit_centavos": 3500,
                "parceiro_nome": "Sitio Verde",
                "produto": "cebola roxa",
            },
        )
        assert c2.status_code == 201
        assert c2.json()["viagem"]["produto"] == "cebola roxa"
        assert c2.json()["viagem"]["unidade"] == "sc"


def test_postgres_repo_list_e_upsert_produto() -> None:
    pool = _FakePool()
    repo = PostgresRepo("postgresql://u:p@localhost:5432/carga", pool=pool)
    ts = datetime(2026, 12, 6, 12, 0, 0, tzinfo=timezone.utc)
    owner = "5511999999999"
    expected_id = build_appwrite_id(f"produto_{owner}_tomate")

    pool.state["fetchall_queue"].append(
        [
            {
                "id": expected_id,
                "owner_id": owner,
                "nome": "Tomate",
                "unidade": "cx",
                "created_at": ts,
                "updated_at": ts,
            }
        ]
    )
    produtos = repo.list_produtos(owner)
    assert len(produtos) == 1
    assert produtos[0]["$id"] == expected_id
    sql_list, params_list = pool.state["executed"][0]
    assert 'ORDER BY LOWER("nome") ASC' in sql_list
    assert params_list == [owner]

    pool.state["fetchone_queue"].append(
        {
            "id": expected_id,
            "owner_id": owner,
            "nome": "Tomate",
            "unidade": "cx",
            "created_at": ts,
            "updated_at": ts,
        }
    )
    upserted = repo.upsert_produto(owner, "  Tomate ", "cx")
    assert upserted["$id"] == expected_id
    assert upserted["unidade"] == "cx"
    sql_upsert, params_upsert = pool.state["executed"][1]
    assert 'ON CONFLICT ("id") DO UPDATE SET' in sql_upsert
    assert '"unidade" = EXCLUDED."unidade"' in sql_upsert
    assert '"updated_at" = NOW()' in sql_upsert
    assert params_upsert == [expected_id, owner, "Tomate", "cx"]


def test_post_pagamentos_parcial_total_e_credito() -> None:
    client, repo = _make_client()
    headers = {"Authorization": "Bearer app-secret"}
    owner = "5511999999999"

    repo.seed(
        "parceiro",
        "cli-1",
        {
            "owner_id": owner,
            "tipo": "cliente",
            "nome": "Mercado Central",
            "telefone": "5511911111111",
        },
    )
    repo.seed(
        "parceiro",
        "cli-2",
        {
            "owner_id": owner,
            "tipo": "cliente",
            "nome": "Sacolão Norte",
            "telefone": None,
        },
    )
    repo.seed(
        "parceiro",
        "cli-sem-venda",
        {
            "owner_id": owner,
            "tipo": "cliente",
            "nome": "Quitanda Nova",
            "telefone": None,
        },
    )

    # cli-1: duas vendas confirmadas (10000 + 20000 = 30000, pago na venda 5000 -> deve 25000)
    repo.seed(
        "venda",
        "v-1",
        {
            "owner_id": owner,
            "viagem_id": "viag-1",
            "parceiro_id": "cli-1",
            "quantidade": 2,
            "preco_unit_centavos": 5000,
            "valor_pago_centavos": 5000,
            "status": CONFIRMADO,
            "$createdAt": "2026-12-01T10:00:00+00:00",
        },
    )
    repo.seed(
        "venda",
        "v-2",
        {
            "owner_id": owner,
            "viagem_id": "viag-1",
            "parceiro_id": "cli-1",
            "quantidade": 4,
            "preco_unit_centavos": 5000,
            "valor_pago_centavos": 0,
            "status": CONFIRMADO,
            "$createdAt": "2026-12-02T10:00:00+00:00",
        },
    )
    # cli-2: venda confirmada de 10000 -> deve 10000
    repo.seed(
        "venda",
        "v-3",
        {
            "owner_id": owner,
            "viagem_id": "viag-1",
            "parceiro_id": "cli-2",
            "quantidade": 2,
            "preco_unit_centavos": 5000,
            "valor_pago_centavos": 0,
            "status": CONFIRMADO,
            "$createdAt": "2026-12-03T10:00:00+00:00",
        },
    )

    with client:
        # 1) Pagamento parcial de cli-1 (10000 de 25000 -> sobra 15000; total geral cai de 35000 para 25000)
        r_parcial = client.post(
            "/api/v1/pagamentos",
            headers=headers,
            json={
                "parceiro_id": "cli-1",
                "valor_centavos": 10000,
                "origem": " PIX ",
                "data": "2026-12-06",
            },
        )
        assert r_parcial.status_code == 201
        b1 = r_parcial.json()
        assert b1["ok"] is True
        pag1 = b1["pagamento"]
        assert pag1["owner_id"] == owner
        assert pag1["parceiro_id"] == "cli-1"
        assert pag1["venda_id"] == "v-2"
        assert type(pag1["valor_centavos"]) is int
        assert pag1["valor_centavos"] == 10000
        assert pag1["data"] == "2026-12-06"
        assert pag1["origem"] == "pix"
        assert pag1["status"] == CONFIRMADO

        assert b1["fiado"]["total_em_aberto_centavos"] == 25000
        por_cli_1 = {c["parceiro_id"]: c for c in b1["fiado"]["clientes"]}
        assert por_cli_1["cli-1"]["saldo_devedor_centavos"] == 15000
        assert por_cli_1["cli-1"]["total_pagamentos_centavos"] == 10000
        assert por_cli_1["cli-1"]["credito_centavos"] == 0
        assert por_cli_1["cli-2"]["saldo_devedor_centavos"] == 10000

        # 2) Pagamento total restante de cli-1 (15000 -> zera cli-1; total geral cai para 10000)
        r_total = client.post(
            "/api/v1/pagamentos",
            headers=headers,
            json={
                "parceiro_id": "cli-1",
                "valor_centavos": 15000,
                "venda_id": "v-1",
            },
        )
        assert r_total.status_code == 201
        b2 = r_total.json()
        assert b2["pagamento"]["venda_id"] == "v-1"
        assert b2["pagamento"]["origem"] == "manual"
        assert b2["fiado"]["total_em_aberto_centavos"] == 10000
        por_cli_2 = {c["parceiro_id"]: c for c in b2["fiado"]["clientes"]}
        assert por_cli_2["cli-1"]["saldo_devedor_centavos"] == 0
        assert por_cli_2["cli-1"]["credito_centavos"] == 0
        assert por_cli_2["cli-1"]["total_pagamentos_centavos"] == 25000

        # 3) Pagamento acima da dívida de cli-2 (14000 sobre 10000 -> zera dívida e gera crédito 4000)
        r_credito = client.post(
            "/api/v1/pagamentos",
            headers=headers,
            json={
                "parceiro_id": "cli-2",
                "valor_centavos": 14000,
                "origem": "manual",
            },
        )
        assert r_credito.status_code == 201
        b3 = r_credito.json()
        assert b3["fiado"]["total_em_aberto_centavos"] == 0
        por_cli_3 = {c["parceiro_id"]: c for c in b3["fiado"]["clientes"]}
        assert por_cli_3["cli-2"]["saldo_devedor_centavos"] == 0
        assert por_cli_3["cli-2"]["credito_centavos"] == 4000
        # Ordenação: saldo_devedor desc (0 == 0), credito desc (cli-2: 4000 > cli-1: 0)
        assert [c["parceiro_id"] for c in b3["fiado"]["clientes"]] == ["cli-2", "cli-1"]

        # 4) Pagamento para parceiro sem vendas -> venda_id == "" e gera crédito integral
        r_sem_venda = client.post(
            "/api/v1/pagamentos",
            headers=headers,
            json={"parceiro_id": "cli-sem-venda", "valor_centavos": 2500},
        )
        assert r_sem_venda.status_code == 201
        b4 = r_sem_venda.json()
        assert b4["pagamento"]["venda_id"] == ""
        por_cli_4 = {c["parceiro_id"]: c for c in b4["fiado"]["clientes"]}
        assert por_cli_4["cli-sem-venda"]["credito_centavos"] == 2500
        assert por_cli_4["cli-sem-venda"]["saldo_devedor_centavos"] == 0

        # GET /api/v1/fiado reflete o mesmo estado atualizado
        r_get = client.get("/api/v1/fiado", headers=headers)
        assert r_get.status_code == 200
        assert r_get.json() == b4["fiado"]


def test_post_pagamentos_validacao_422_e_404_parceiro() -> None:
    client, repo = _make_client()
    headers = {"Authorization": "Bearer app-secret"}
    owner = "5511999999999"
    outro_owner = "5511888888888"

    repo.seed(
        "parceiro",
        "cli-ok",
        {"owner_id": owner, "tipo": "cliente", "nome": "Cliente OK"},
    )
    repo.seed(
        "parceiro",
        "cli-outro",
        {"owner_id": outro_owner, "tipo": "cliente", "nome": "Cliente Outro"},
    )

    with client:
        # Sem auth -> 401
        r_401 = client.post(
            "/api/v1/pagamentos",
            json={"parceiro_id": "cli-ok", "valor_centavos": 1000},
        )
        assert r_401.status_code == 401

        # valor_centavos <= 0, float, bool, parceiro_id vazio, data inválida -> 422
        for bad in (
            {"parceiro_id": "cli-ok", "valor_centavos": 0},
            {"parceiro_id": "cli-ok", "valor_centavos": -500},
            {"parceiro_id": "cli-ok", "valor_centavos": 10.5},
            {"parceiro_id": "cli-ok", "valor_centavos": 100.0},
            {"parceiro_id": "cli-ok", "valor_centavos": True},
            {"parceiro_id": "   ", "valor_centavos": 1000},
            {"parceiro_id": "cli-ok", "valor_centavos": 1000, "data": "06/12/2026"},
        ):
            r_bad = client.post("/api/v1/pagamentos", headers=headers, json=bad)
            assert r_bad.status_code == 422

        # origem inválida -> 422 origem_invalida
        r_origem = client.post(
            "/api/v1/pagamentos",
            headers=headers,
            json={
                "parceiro_id": "cli-ok",
                "valor_centavos": 1000,
                "origem": "cartao",
            },
        )
        assert r_origem.status_code == 422
        assert r_origem.json() == {"ok": False, "error": "origem_invalida"}

        # parceiro inexistente -> 404 parceiro_not_found
        r_missing = client.post(
            "/api/v1/pagamentos",
            headers=headers,
            json={"parceiro_id": "cli-inexistente", "valor_centavos": 1000},
        )
        assert r_missing.status_code == 404
        assert r_missing.json() == {"ok": False, "error": "parceiro_not_found"}

        # parceiro de outro owner -> 404 parceiro_not_found
        r_outro = client.post(
            "/api/v1/pagamentos",
            headers=headers,
            json={"parceiro_id": "cli-outro", "valor_centavos": 1000},
        )
        assert r_outro.status_code == 404
        assert r_outro.json() == {"ok": False, "error": "parceiro_not_found"}
