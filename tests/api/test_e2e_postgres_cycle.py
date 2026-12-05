"""Teste E2E real contra o PostgreSQL local (`carga`) exercitando o ciclo completo via HTTP."""

from __future__ import annotations

import json
import os
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock
from urllib.parse import urlsplit, urlunsplit
from uuid import uuid4

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg import sql

from api.app import Settings, create_app
from api.postgres_repo import PostgresRepo
from domain.entidades import (
    CANCELADO,
    CONFIRMADO,
    ORIGEM_LANCAMENTO_TRANSFERENCIA,
    TIPO_CLIENTE,
    TIPO_FORNECEDOR,
    VIAGEM_ABERTA,
    VIAGEM_ENCERRADA,
)
from domain.matching import normalizar_nome
from functions.common.appwrite_repo import ConflictError
from functions.common.gemini_extractor import GeminiExtractor
from functions.common.ids import build_appwrite_id
from tests.functions.fakes import FakeEvolutionClient

_REPO_ROOT = Path(__file__).resolve().parents[2]
_API_ENV_PATH = _REPO_ROOT / "api" / ".env"

_CLEANUP_TABLES: tuple[str, ...] = (
    "compra",
    "venda",
    "gasto",
    "perda",
    "pagamento",
    "lancamento_raw",
    "mensagem",
    "conversa",
    "parceiro",
    "viagem",
)


def _ler_env_value(env_path: Path, key: str) -> str | None:
    """Lê uma chave de um arquivo `.env` sem expor ou logar segredos."""
    if not env_path.is_file():
        return None
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, _, v = line.partition("=")
        if k.strip() == key:
            val = v.strip()
            if len(val) >= 2 and val[0] == val[-1] and val[0] in {"'", '"'}:
                val = val[1:-1]
            return val
    return None


def _resolver_database_url_local() -> str:
    """Resolve `DATABASE_URL` para `127.0.0.1:5432/carga` ou pula graciosamente."""
    raw_url = os.environ.get("E2E_DATABASE_URL") or _ler_env_value(_API_ENV_PATH, "DATABASE_URL")
    if not raw_url:
        pytest.skip("api/.env ausente ou sem DATABASE_URL — pulando teste E2E PostgreSQL")

    parsed = urlsplit(raw_url)
    host = parsed.hostname or "127.0.0.1"
    port = parsed.port or 5432
    db_path = parsed.path or "/carga"

    # Quando `api/.env` aponta para o service Docker `postgres`, traduz para loopback do host.
    if host in {"postgres", "db", "carga_evolution_postgres"}:
        userinfo = ""
        if parsed.username is not None:
            userinfo = parsed.username
            if parsed.password is not None:
                userinfo = f"{userinfo}:{parsed.password}"
            userinfo = f"{userinfo}@"
        netloc = f"{userinfo}127.0.0.1:{port}"
        local_url = urlunsplit(parsed._replace(netloc=netloc, path=db_path))
    else:
        local_url = raw_url

    try:
        with psycopg.connect(local_url, connect_timeout=2) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1")
                cur.fetchone()
    except Exception:
        pytest.skip("PostgreSQL local (127.0.0.1:5432/carga) indisponível para teste E2E")

    return local_url


def _make_sequential_gemini(responses: list[dict[str, object]]) -> GeminiExtractor:
    """Cria `GeminiExtractor` determinístico que devolve respostas JSON em sequência."""
    fake_client = MagicMock()
    fake_client.models.generate_content.side_effect = [
        SimpleNamespace(text=json.dumps(payload, ensure_ascii=False))
        for payload in responses
    ]
    return GeminiExtractor(client=fake_client, model="gemini-3.5-flash-lite")


def _text_webhook(owner_id: str, message_id: str, texto: str) -> dict[str, object]:
    return {
        "event": "messages.upsert",
        "instance": "carga",
        "data": {
            "key": {
                "remoteJid": f"{owner_id}@s.whatsapp.net",
                "fromMe": False,
                "id": message_id,
            },
            "messageType": "conversation",
            "message": {"conversation": texto},
        },
    }


def _audio_webhook(owner_id: str, message_id: str) -> dict[str, object]:
    return {
        "event": "messages.upsert",
        "instance": "carga",
        "data": {
            "key": {
                "remoteJid": f"{owner_id}@s.whatsapp.net",
                "fromMe": False,
                "id": message_id,
            },
            "messageType": "audioMessage",
            "message": {
                "audioMessage": {
                    "mimetype": "audio/ogg; codecs=opus",
                }
            },
        },
    }


def _cleanup_owner(repo: PostgresRepo, owner_id: str) -> None:
    """Remove todos os registros sintéticos criados pelo teste em todas as tabelas."""
    with repo.pool.connection() as conn:
        with conn.cursor() as cur:
            for table in _CLEANUP_TABLES:
                cur.execute(
                    sql.SQL("DELETE FROM {} WHERE owner_id = %s").format(
                        sql.Identifier(table)
                    ),
                    (owner_id,),
                )


def test_e2e_ciclo_completo_postgres_real() -> None:
    """Valida ciclo completo ponta a ponta contra o PostgreSQL `carga` via FastAPI TestClient."""
    db_url = _resolver_database_url_local()
    # Owner sintético exclusivamente numérico para compatibilidade com normalizar_telefone
    # e isolamento completo contra números reais.
    owner_id = f"5500{uuid4().int % 10**11:011d}"
    msg_prefix = f"E2E-{uuid4().hex[:8]}"
    webhook_token = "e2e-postgres-local-token"

    repo = PostgresRepo(db_url, min_size=1, max_size=4)
    repo.ensure_schema()

    evo = FakeEvolutionClient()
    gemini = _make_sequential_gemini(
        [
            # 3. "gastei 180 de diesel"
            {
                "tipo": "gasto",
                "categoria": "diesel",
                "valor_centavos": 18000,
            },
            # 4. "comprei 100 caixas de laranja a 2,15 do Seu João"
            {
                "tipo": "compra",
                "itens": [
                    {
                        "produto": "laranja",
                        "quantidade": 100,
                        "preco_unit_centavos": 215,
                    }
                ],
                "parceiro_nome": "Seu João",
                "unidade": "cx",
            },
            # 5. "vendi 40 caixas a 3,50 pro Mercado Central, pagou 100"
            {
                "tipo": "venda",
                "itens": [
                    {
                        "produto": "laranja",
                        "quantidade": 40,
                        "preco_unit_centavos": 350,
                    }
                ],
                "parceiro_nome": "Mercado Central",
                "valor_pago_centavos": 10000,
                "unidade": "cx",
            },
            # 8. "recebi 40 do Mercado Central"
            {
                "tipo": "pagamento",
                "valor_centavos": 4000,
                "parceiro_nome": "Mercado Central",
            },
            # 11. Resposta por ÁUDIO confirmando transferência da sobra para Juazeiro
            {
                "tipo": "confirmar",
                "transcricao": "sim, pode transferir",
            },
        ]
    )

    settings = Settings(
        database_url="",
        webhook_token=webhook_token,
        allowed_numbers=owner_id,
        evolution_api_url="http://fake-evolution",
        evolution_api_key="fake-key",
        evolution_instance="carga",
        gemini_api_key="fake-gemini",
        gemini_model="gemini-3.5-flash-lite",
        enable_scheduler=False,
    )
    app = create_app(
        repo=repo,
        evolution=evo,
        gemini=gemini,
        settings=settings,
        enable_scheduler=False,
    )
    headers = {"X-Webhook-Token": webhook_token}

    try:
        # 1. Seed de 2 parceiros reais no Postgres para o owner sintético
        fornecedor_id = build_appwrite_id(f"e2e_forn_{owner_id}")
        cliente_id = build_appwrite_id(f"e2e_cli_{owner_id}")
        repo.create_record(
            "parceiro",
            fornecedor_id,
            {
                "owner_id": owner_id,
                "tipo": TIPO_FORNECEDOR,
                "nome": "João Silva",
                "nome_normalizado": normalizar_nome("João Silva"),
                "apelidos": ["Seu João"],
            },
        )
        repo.create_record(
            "parceiro",
            cliente_id,
            {
                "owner_id": owner_id,
                "tipo": TIPO_CLIENTE,
                "nome": "Mercado Central",
                "nome_normalizado": normalizar_nome("Mercado Central"),
                "apelidos": ["Central"],
            },
        )

        with TestClient(app) as client:
            # 2. POST /webhook com "nova viagem Petrolina"
            r_open = client.post(
                "/webhook",
                headers=headers,
                json=_text_webhook(owner_id, f"{msg_prefix}-02", "nova viagem Petrolina"),
            )
            assert r_open.status_code == 200
            assert r_open.json()["queued"] is True

            viagem_petrolina = repo.get_viagem_aberta(owner_id)
            assert viagem_petrolina is not None
            assert viagem_petrolina["status"] == VIAGEM_ABERTA
            assert viagem_petrolina["origem"] == "Petrolina"
            petrolina_id = str(viagem_petrolina["$id"])

            # 3. POST /webhook com "gastei 180 de diesel"
            r_gasto = client.post(
                "/webhook",
                headers=headers,
                json=_text_webhook(owner_id, f"{msg_prefix}-03", "gastei 180 de diesel"),
            )
            assert r_gasto.status_code == 200
            gastos = repo.list_lancamentos(
                "gasto", owner_id, viagem_id=petrolina_id, status=CONFIRMADO
            )
            assert len(gastos) == 1
            assert gastos[0]["categoria"] == "diesel"
            assert gastos[0]["valor_centavos"] == 18000
            diesel_gasto_id = str(gastos[0]["$id"])

            # 4. POST /webhook com "comprei 100 caixas de laranja a 2,15 do Seu João"
            r_compra = client.post(
                "/webhook",
                headers=headers,
                json=_text_webhook(
                    owner_id,
                    f"{msg_prefix}-04",
                    "comprei 100 caixas de laranja a 2,15 do Seu João",
                ),
            )
            assert r_compra.status_code == 200
            compras = repo.list_lancamentos(
                "compra", owner_id, viagem_id=petrolina_id, status=CONFIRMADO
            )
            assert len(compras) == 1
            assert compras[0]["quantidade"] == 100
            assert compras[0]["preco_unit_centavos"] == 215
            assert compras[0]["parceiro_id"] == fornecedor_id

            viagem_petrolina_atual = repo.get_record("viagem", petrolina_id)
            assert viagem_petrolina_atual is not None
            assert viagem_petrolina_atual["produto"] == "laranja"
            assert viagem_petrolina_atual["unidade"] == "cx"

            # 5. POST /webhook com "vendi 40 caixas a 3,50 pro Mercado Central, pagou 100"
            r_venda = client.post(
                "/webhook",
                headers=headers,
                json=_text_webhook(
                    owner_id,
                    f"{msg_prefix}-05",
                    "vendi 40 caixas a 3,50 pro Mercado Central, pagou 100",
                ),
            )
            assert r_venda.status_code == 200
            vendas = repo.list_lancamentos(
                "venda", owner_id, viagem_id=petrolina_id, status=CONFIRMADO
            )
            assert len(vendas) == 1
            assert vendas[0]["quantidade"] == 40
            assert vendas[0]["preco_unit_centavos"] == 350
            assert vendas[0]["valor_pago_centavos"] == 10000
            assert vendas[0]["parceiro_id"] == cliente_id
            # Fiado: 40 * 350 - 10000 = 4000 centavos (R$ 40,00)
            assert (
                vendas[0]["quantidade"] * vendas[0]["preco_unit_centavos"]
                - vendas[0]["valor_pago_centavos"]
            ) == 4000

            # 6. POST /webhook com "resumo"
            r_resumo = client.post(
                "/webhook",
                headers=headers,
                json=_text_webhook(owner_id, f"{msg_prefix}-06", "resumo"),
            )
            assert r_resumo.status_code == 200
            msg_resumo = evo.sent_messages[-1][1]
            for trecho in (
                "Petrolina",
                "laranja",
                "100 cx",
                "R$ 180,00",
                "40 cx",
                "R$ 140,00",
                "R$ 40,00",
                "60 cx",
                "empata vendendo o restante",
            ):
                assert trecho in msg_resumo, f"Trecho ausente no resumo: {trecho!r}\n{msg_resumo}"

            # 7. POST /webhook com "fiado" e "fiado Central"
            r_fiado = client.post(
                "/webhook",
                headers=headers,
                json=_text_webhook(owner_id, f"{msg_prefix}-07a", "fiado"),
            )
            assert r_fiado.status_code == 200
            msg_fiado = evo.sent_messages[-1][1]
            assert "Mercado Central" in msg_fiado
            assert "R$ 40,00" in msg_fiado

            r_fiado_cli = client.post(
                "/webhook",
                headers=headers,
                json=_text_webhook(owner_id, f"{msg_prefix}-07b", "fiado Central"),
            )
            assert r_fiado_cli.status_code == 200
            msg_fiado_cli = evo.sent_messages[-1][1]
            assert "Mercado Central" in msg_fiado_cli
            assert "R$ 40,00" in msg_fiado_cli

            # 8. POST /webhook com "recebi 40 do Mercado Central"
            r_pag = client.post(
                "/webhook",
                headers=headers,
                json=_text_webhook(
                    owner_id, f"{msg_prefix}-08", "recebi 40 do Mercado Central"
                ),
            )
            assert r_pag.status_code == 200
            pagamentos = repo.list_lancamentos("pagamento", owner_id, status=CONFIRMADO)
            assert len(pagamentos) == 1
            assert pagamentos[0]["parceiro_id"] == cliente_id
            assert pagamentos[0]["valor_centavos"] == 4000
            msg_pag = evo.sent_messages[-1][1]
            assert "conta quitada!" in msg_pag

            # 9. POST /webhook com "hoje"
            r_hoje = client.post(
                "/webhook",
                headers=headers,
                json=_text_webhook(owner_id, f"{msg_prefix}-09", "hoje"),
            )
            assert r_hoje.status_code == 200
            msg_hoje = evo.sent_messages[-1][1]
            assert "Lançamentos de hoje" in msg_hoje
            assert "1." in msg_hoje
            assert "2." in msg_hoje
            assert "3." in msg_hoje
            assert "4." in msg_hoje
            assert "diesel" in msg_hoje
            assert "João Silva" in msg_hoje
            assert "Mercado Central" in msg_hoje

            # 10. POST /webhook com "desfaz o diesel"
            r_desfaz = client.post(
                "/webhook",
                headers=headers,
                json=_text_webhook(owner_id, f"{msg_prefix}-10", "desfaz o diesel"),
            )
            assert r_desfaz.status_code == 200
            gasto_diesel_pos = repo.get_record("gasto", diesel_gasto_id)
            assert gasto_diesel_pos is not None
            assert gasto_diesel_pos["status"] == CANCELADO

            # 11. POST /webhook com "nova viagem Juazeiro" -> pergunta sobra -> confirma por ÁUDIO
            r_nova = client.post(
                "/webhook",
                headers=headers,
                json=_text_webhook(owner_id, f"{msg_prefix}-11a", "nova viagem Juazeiro"),
            )
            assert r_nova.status_code == 200
            msg_pergunta_sobra = evo.sent_messages[-1][1]
            assert "60 cx" in msg_pergunta_sobra
            assert "*1*" in msg_pergunta_sobra
            assert "*2*" in msg_pergunta_sobra
            assert "*3*" in msg_pergunta_sobra

            audio_msg_id = f"{msg_prefix}-11b"
            r_audio = client.post(
                "/webhook",
                headers=headers,
                json=_audio_webhook(owner_id, audio_msg_id),
            )
            assert r_audio.status_code == 200
            assert audio_msg_id in evo.downloaded_ids

            # Verifica Petrolina encerrada com perda de transferência (60 cx, 12900 centavos)
            petrolina_final = repo.get_record("viagem", petrolina_id)
            assert petrolina_final is not None
            assert petrolina_final["status"] == VIAGEM_ENCERRADA

            perdas_petrolina = repo.list_lancamentos(
                "perda", owner_id, viagem_id=petrolina_id, status=CONFIRMADO
            )
            assert len(perdas_petrolina) == 1
            assert perdas_petrolina[0]["origem"] == ORIGEM_LANCAMENTO_TRANSFERENCIA
            assert perdas_petrolina[0]["quantidade"] == 60
            assert perdas_petrolina[0]["valor_centavos"] == 12900

            # Verifica Juazeiro aberta com produto/unidade herdados e compra de transferência
            viagem_juazeiro = repo.get_viagem_aberta(owner_id)
            assert viagem_juazeiro is not None
            assert viagem_juazeiro["status"] == VIAGEM_ABERTA
            assert viagem_juazeiro["origem"] == "Juazeiro"
            assert viagem_juazeiro["produto"] == "laranja"
            assert viagem_juazeiro["unidade"] == "cx"
            juazeiro_id = str(viagem_juazeiro["$id"])

            compras_juazeiro = repo.list_lancamentos(
                "compra", owner_id, viagem_id=juazeiro_id, status=CONFIRMADO
            )
            assert len(compras_juazeiro) == 1
            assert compras_juazeiro[0]["origem"] == ORIGEM_LANCAMENTO_TRANSFERENCIA
            assert compras_juazeiro[0]["quantidade"] == 60
            assert compras_juazeiro[0]["preco_unit_centavos"] == 215

            # Verifica índice único `uq_viagem_owner_aberta` e exatamente 1 viagem aberta
            with repo.pool.connection() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        "SELECT COUNT(*) AS total FROM viagem WHERE owner_id = %s AND status = 'aberta'",
                        (owner_id,),
                    )
                    row_cnt = cur.fetchone()
                    assert row_cnt is not None
                    assert row_cnt["total"] == 1

                    cur.execute(
                        "SELECT indexname FROM pg_indexes WHERE tablename = 'viagem' AND indexname = 'uq_viagem_owner_aberta'"
                    )
                    assert cur.fetchone() is not None

            with pytest.raises(ConflictError):
                repo.create_record(
                    "viagem",
                    build_appwrite_id(f"dup_aberta_{owner_id}"),
                    {
                        "owner_id": owner_id,
                        "data": "2026-12-05",
                        "origem": "Duplicada",
                        "status": VIAGEM_ABERTA,
                    },
                )

            # 12. POST /admin/resumo-noturno com header X-Webhook-Token
            sent_before = len(evo.sent_messages)
            r_noturno = client.post("/admin/resumo-noturno", headers=headers)
            assert r_noturno.status_code == 200
            body_noturno = r_noturno.json()
            assert body_noturno["ok"] is True
            assert body_noturno["enviados"] >= 1

            msgs_noturno_owner = [
                texto
                for destino, texto in evo.sent_messages[sent_before:]
                if destino == owner_id
            ]
            assert len(msgs_noturno_owner) == 1
            assert "Resumo da viagem (Juazeiro):" in msgs_noturno_owner[0]
            assert "Lançamentos de hoje" in msgs_noturno_owner[0]

            # Todas as 5 chamadas planejadas ao Gemini foram consumidas exatamente
            assert gemini._client.models.generate_content.call_count == 5
    finally:
        try:
            _cleanup_owner(repo, owner_id)
        finally:
            repo.close()
