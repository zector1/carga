"""Testes unitários e de integração em memória da API FastAPI."""

from __future__ import annotations

import json
from types import SimpleNamespace
from unittest.mock import MagicMock

from fastapi.testclient import TestClient

from api.app import Settings, create_app
from domain.entidades import CANCELADO, CONFIRMADO, PENDENTE
from functions.common.gemini_extractor import GeminiExtractor
from functions.processar.processor import ESTADO_AGUARDANDO, ESTADO_OCIOSA
from tests.functions.fakes import FakeEvolutionClient, InMemoryRepo


class ApiInMemoryRepo(InMemoryRepo):
    """Subclasse de ``InMemoryRepo`` com ``ping()`` para o healthcheck da API."""

    def __init__(self, ping_ok: bool = True) -> None:
        super().__init__()
        self.ping_ok = ping_ok

    def ping(self) -> bool:
        return self.ping_ok


def _make_gemini(payload_dict: dict) -> GeminiExtractor:
    fake_client = MagicMock()
    fake_client.models.generate_content.return_value = SimpleNamespace(
        text=json.dumps(payload_dict)
    )
    return GeminiExtractor(client=fake_client, model="gemini-3.5-flash-lite")


def _make_settings(**overrides: object) -> Settings:
    defaults: dict[str, object] = {
        "database_url": "postgresql://user:pass@localhost:5432/carga",
        "webhook_token": "segredo-webhook",
        "allowed_numbers": "5511999999999",
        "evolution_api_url": "http://evolution:8080",
        "evolution_api_key": "evo-key",
        "evolution_instance": "carga",
        "gemini_api_key": "gem-key",
        "gemini_model": "gemini-3.5-flash-lite",
        "enable_scheduler": False,
    }
    defaults.update(overrides)
    return Settings(**defaults)  # type: ignore[arg-type]


def _webhook_payload(
    *,
    message_id: str = "MSG-API-1",
    remote_jid: str = "5511999999999@s.whatsapp.net",
    texto: str = "gastei 150 reais de diesel",
) -> dict:
    return {
        "event": "messages.upsert",
        "instance": "carga",
        "data": {
            "key": {
                "remoteJid": remote_jid,
                "fromMe": False,
                "id": message_id,
            },
            "messageType": "conversation",
            "message": {"conversation": texto},
        },
    }


def test_health_ok_e_erro_503() -> None:
    repo = ApiInMemoryRepo(ping_ok=True)
    app = create_app(
        repo=repo,
        evolution=FakeEvolutionClient(),
        gemini=_make_gemini({"tipo": "gasto", "categoria": "combustivel", "valor_centavos": 15000}),
        settings=_make_settings(),
        enable_scheduler=False,
    )

    with TestClient(app) as client:
        resp_ok = client.get("/health")
        assert resp_ok.status_code == 200
        assert resp_ok.json() == {"ok": True, "db": "ok"}

        repo.ping_ok = False
        resp_err = client.get("/health")
        assert resp_err.status_code == 503
        assert resp_err.json() == {"ok": False, "db": "error"}


def test_webhook_token_ausente_ou_invalido_retorna_401() -> None:
    repo = ApiInMemoryRepo()
    evo = FakeEvolutionClient()
    gemini = _make_gemini({"tipo": "gasto", "categoria": "combustivel", "valor_centavos": 15000})
    app = create_app(
        repo=repo,
        evolution=evo,
        gemini=gemini,
        settings=_make_settings(),
        enable_scheduler=False,
    )

    with TestClient(app) as client:
        resp_missing = client.post("/webhook", json=_webhook_payload())
        assert resp_missing.status_code == 401
        assert resp_missing.json() == {"ok": False, "error": "unauthorized"}

        resp_invalid = client.post(
            "/webhook",
            json=_webhook_payload(),
            headers={"x-webhook-token": "token-errado"},
        )
        assert resp_invalid.status_code == 401
        assert resp_invalid.json() == {"ok": False, "error": "unauthorized"}

    assert repo._tbl("gasto") == {}
    assert evo.sent_messages == []


def test_webhook_gasto_background_deduplicacao_e_desfaz() -> None:
    repo = ApiInMemoryRepo()
    repo.seed(
        "viagem",
        "viagem-1",
        {
            "owner_id": "5511999999999",
            "data": "2026-12-04",
            "origem": "CEASA",
            "status": "aberta",
        },
    )
    evo = FakeEvolutionClient()
    gemini = _make_gemini(
        {
            "tipo": "gasto",
            "categoria": "combustivel",
            "valor_centavos": 15000,
        }
    )
    app = create_app(
        repo=repo,
        evolution=evo,
        gemini=gemini,
        settings=_make_settings(),
        enable_scheduler=False,
    )

    with TestClient(app) as client:
        resp1 = client.post(
            "/webhook?token=segredo-webhook",
            json=_webhook_payload(message_id="MSG-GASTO-1", texto="gastei 150 de diesel"),
        )
        assert resp1.status_code == 200
        body1 = resp1.json()
        assert body1["ok"] is True
        assert body1["queued"] is True
        assert body1["mensagem_id"] == "MSG-GASTO-1"

        gastos = list(repo._tbl("gasto").values())
        assert len(gastos) == 1
        assert gastos[0]["status"] == CONFIRMADO
        assert gastos[0]["valor_centavos"] == 15000
        assert gastos[0]["categoria"] == "combustivel"
        assert gastos[0]["viagem_id"] == "viagem-1"

        assert len(evo.sent_messages) == 1
        destino, texto_confirmacao = evo.sent_messages[0]
        assert destino == "5511999999999"
        assert "Gasto (combustivel)" in texto_confirmacao
        assert "R$ 150,00" in texto_confirmacao
        assert "desfaz" in texto_confirmacao
        assert "\n" not in texto_confirmacao

        conversa_ociosa = repo.get_conversa("5511999999999")
        assert conversa_ociosa is not None
        assert conversa_ociosa["estado"] == ESTADO_OCIOSA

        # Reenvio com o mesmo message_id não deve duplicar gasto nem mensagem
        resp_dup = client.post(
            "/webhook?token=segredo-webhook",
            json=_webhook_payload(message_id="MSG-GASTO-1", texto="gastei 150 de diesel"),
        )
        assert resp_dup.status_code == 200
        assert resp_dup.json() == {
            "ok": True,
            "duplicate": True,
            "mensagem_id": "MSG-GASTO-1",
        }
        assert len(repo._tbl("gasto")) == 1
        assert len(evo.sent_messages) == 1

        # Cancelamento via "desfaz" no modelo otimista
        resp_desfaz = client.post(
            "/webhook?token=segredo-webhook",
            json=_webhook_payload(message_id="MSG-DESFAZ-1", texto="desfaz"),
        )
        assert resp_desfaz.status_code == 200
        assert resp_desfaz.json()["queued"] is True

        gastos_atualizados = list(repo._tbl("gasto").values())
        assert len(gastos_atualizados) == 1
        assert gastos_atualizados[0]["status"] == CANCELADO

        conversa_final = repo.get_conversa("5511999999999")
        assert conversa_final is not None
        assert conversa_final["estado"] == ESTADO_OCIOSA
        assert len(evo.sent_messages) == 2
        assert "Desfeito" in evo.sent_messages[1][1]


def test_webhook_gasto_fora_padrao_exige_confirmacao_sim() -> None:
    repo = ApiInMemoryRepo()
    repo.seed(
        "viagem",
        "viagem-1",
        {
            "owner_id": "5511999999999",
            "data": "2026-12-04",
            "origem": "CEASA",
            "status": "aberta",
        },
    )
    evo = FakeEvolutionClient()
    gemini = _make_gemini(
        {
            "tipo": "gasto",
            "categoria": "combustivel",
            "valor_centavos": 600_000,
        }
    )
    app = create_app(
        repo=repo,
        evolution=evo,
        gemini=gemini,
        settings=_make_settings(),
        enable_scheduler=False,
    )

    with TestClient(app) as client:
        resp1 = client.post(
            "/webhook?token=segredo-webhook",
            json=_webhook_payload(message_id="MSG-GASTO-ALTO", texto="gastei 6000 de diesel"),
        )
        assert resp1.status_code == 200

        gastos = list(repo._tbl("gasto").values())
        assert len(gastos) == 1
        assert gastos[0]["status"] == PENDENTE
        conversa_aguardando = repo.get_conversa("5511999999999")
        assert conversa_aguardando is not None
        assert conversa_aguardando["estado"] == ESTADO_AGUARDANDO
        assert "\n" not in evo.sent_messages[0][1]
        assert "R$ 6.000,00" in evo.sent_messages[0][1]

        resp_sim = client.post(
            "/webhook?token=segredo-webhook",
            json=_webhook_payload(message_id="MSG-SIM-ALTO", texto="sim"),
        )
        assert resp_sim.status_code == 200

        gastos_atualizados = list(repo._tbl("gasto").values())
        assert gastos_atualizados[0]["status"] == CONFIRMADO
        conversa_final = repo.get_conversa("5511999999999")
        assert conversa_final is not None
        assert conversa_final["estado"] == ESTADO_OCIOSA
        assert "Confirmado" in evo.sent_messages[1][1]


def test_admin_resumo_noturno_auth_e_envio_brl() -> None:
    repo = ApiInMemoryRepo()
    repo.seed(
        "viagem",
        "viagem-1",
        {
            "owner_id": "5511999999999",
            "data": "2026-12-04",
            "origem": "CEASA",
            "status": "aberta",
        },
    )
    repo.seed(
        "venda",
        "venda-1",
        {
            "owner_id": "5511999999999",
            "viagem_id": "viagem-1",
            "parceiro_id": "cli-1",
            "quantidade": 10,
            "preco_unit_centavos": 5000,
            "valor_pago_centavos": 50000,
            "status": CONFIRMADO,
        },
    )
    evo = FakeEvolutionClient()
    gemini = _make_gemini({"tipo": "gasto", "valor_centavos": 100})
    app = create_app(
        repo=repo,
        evolution=evo,
        gemini=gemini,
        settings=_make_settings(),
        enable_scheduler=False,
    )

    with TestClient(app) as client:
        resp_unauth = client.post("/admin/resumo-noturno")
        assert resp_unauth.status_code == 401
        assert resp_unauth.json() == {"ok": False, "error": "unauthorized"}

        resp_ok = client.post(
            "/admin/resumo-noturno",
            headers={"Authorization": "Bearer segredo-webhook"},
        )
        assert resp_ok.status_code == 200
        assert resp_ok.json() == {"ok": True, "enviados": 1}

    assert len(evo.sent_messages) == 1
    owner, msg = evo.sent_messages[0]
    assert owner == "5511999999999"
    assert "R$ 500,00" in msg
    assert "Resumo da viagem (CEASA):" in msg


def test_settings_from_env_defaults_e_overrides(monkeypatch: object) -> None:
    for key in (
        "DATABASE_URL",
        "WEBHOOK_TOKEN",
        "ALLOWED_NUMBERS",
        "EVOLUTION_API_URL",
        "EVOLUTION_API_KEY",
        "EVOLUTION_INSTANCE",
        "GEMINI_API_KEY",
        "GEMINI_MODEL",
        "ENABLE_SCHEDULER",
    ):
        monkeypatch.delenv(key, raising=False)  # type: ignore[attr-defined]

    cfg_default = Settings.from_env()
    assert cfg_default.database_url == ""
    assert cfg_default.webhook_token == ""
    assert cfg_default.allowed_numbers == ""
    assert cfg_default.evolution_api_url == ""
    assert cfg_default.evolution_api_key == ""
    assert cfg_default.evolution_instance == "carga"
    assert cfg_default.gemini_api_key == ""
    assert cfg_default.gemini_model == "gemini-3.5-flash-lite"
    assert cfg_default.enable_scheduler is True

    monkeypatch.setenv("DATABASE_URL", "postgresql://u:p@db:5432/carga")  # type: ignore[attr-defined]
    monkeypatch.setenv("ENABLE_SCHEDULER", "false")  # type: ignore[attr-defined]
    cfg_custom = Settings.from_env()
    assert cfg_custom.database_url == "postgresql://u:p@db:5432/carga"
    assert cfg_custom.enable_scheduler is False


def test_scheduler_inicia_com_cron_20h_sp_e_encerra_no_teardown() -> None:
    repo = ApiInMemoryRepo()
    evo = FakeEvolutionClient()
    gemini = _make_gemini({"tipo": "gasto", "valor_centavos": 100})
    app = create_app(
        repo=repo,
        evolution=evo,
        gemini=gemini,
        settings=_make_settings(enable_scheduler=True),
        enable_scheduler=True,
    )

    with TestClient(app):
        scheduler = app.state.scheduler
        assert scheduler is not None
        assert scheduler.running is True
        job = scheduler.get_job("resumo_noturno")
        assert job is not None
        assert str(job.trigger.timezone) == "America/Sao_Paulo"

    assert app.state.scheduler.running is False
