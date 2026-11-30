"""Testes unitários da Appwrite Function webhook."""

from __future__ import annotations

import json

from functions.common.ids import build_appwrite_id
from functions.webhook.handler import handle_context, processar_webhook
from tests.functions.fakes import FakeContext, FakeReq, InMemoryRepo


def _payload_upsert(
    *,
    message_id: str = "MSG12345",
    remote_jid: str = "5511999999999@s.whatsapp.net",
    from_me: bool = False,
    texto: str = "comprei 100 caixas a 2 reais",
    extra_key: dict | None = None,
    event: str = "messages.upsert",
) -> dict:
    key = {"remoteJid": remote_jid, "fromMe": from_me, "id": message_id}
    if extra_key:
        key.update(extra_key)
    return {
        "event": event,
        "instance": "carga",
        "data": {
            "key": key,
            "messageType": "conversation",
            "message": {"conversation": texto},
        },
    }


def test_webhook_token_invalido_retorna_401() -> None:
    repo = InMemoryRepo()
    req = FakeReq(
        body=json.dumps(_payload_upsert()),
        headers={"x-webhook-token": "errado"},
    )
    status, data = processar_webhook(
        req,
        repo,
        webhook_token="segredo-correto",
        allowed_numbers_csv="5511999999999",
        processar_function_id="processar",
    )
    assert status == 401
    assert data["ok"] is False
    assert repo.executions == []


def test_webhook_aceita_token_por_query_e_dispara_async() -> None:
    repo = InMemoryRepo()
    ctx = FakeContext(
        FakeReq(
            body=json.dumps(_payload_upsert(message_id="MSG-VALID-1")),
            query={"token": "segredo-correto"},
        )
    )
    status, data = handle_context(
        ctx,
        repo,
        webhook_token="segredo-correto",
        allowed_numbers_csv="5511999999999",
        processar_function_id="processar",
    )
    assert status == 200
    assert data == {"ok": True, "queued": True, "mensagem_id": "MSG-VALID-1"}
    assert len(repo.executions) == 1
    assert repo.executions[0]["function_id"] == "processar"
    assert repo.executions[0]["xasync"] is True
    assert repo.executions[0]["payload"]["owner_id"] == "5511999999999"


def test_webhook_ignora_from_me_grupo_evento_e_fora_whitelist() -> None:
    repo = InMemoryRepo()
    casos = [
        ("from_me", _payload_upsert(from_me=True)),
        ("group", _payload_upsert(remote_jid="120363000000000@g.us")),
        ("event", _payload_upsert(event="messages.update")),
        ("not_allowed", _payload_upsert(remote_jid="5511888887777@s.whatsapp.net")),
    ]
    for esperado, payload in casos:
        req = FakeReq(body=json.dumps(payload), query={"token": "tok"})
        status, data = processar_webhook(
            req,
            repo,
            webhook_token="tok",
            allowed_numbers_csv="5511999999999",
            processar_function_id="processar",
        )
        assert status == 200
        assert data["ignored"] == esperado
    assert repo.executions == []


def test_webhook_resolve_lid_via_remote_jid_alt_e_sender_pn() -> None:
    repo = InMemoryRepo()
    payload_alt = _payload_upsert(
        message_id="LID-1",
        remote_jid="98765432101234@lid",
        extra_key={"remoteJidAlt": "5511999999999@s.whatsapp.net"},
    )
    status, data = processar_webhook(
        FakeReq(body=json.dumps(payload_alt), headers={"authorization": "Bearer tok"}),
        repo,
        webhook_token="tok",
        allowed_numbers_csv="5511999999999",
        processar_function_id="processar",
    )
    assert status == 200
    assert data["queued"] is True
    assert repo.executions[0]["payload"]["owner_id"] == "5511999999999"

    payload_lid_sem_alt = _payload_upsert(
        message_id="LID-2",
        remote_jid="5511999999999@lid",
    )
    status2, data2 = processar_webhook(
        FakeReq(body=json.dumps(payload_lid_sem_alt), query={"token": "tok"}),
        repo,
        webhook_token="tok",
        allowed_numbers_csv="5511999999999",
        processar_function_id="processar",
    )
    assert status2 == 200
    assert data2["ignored"] == "not_allowed"


def test_webhook_duplicado_409_nao_reprocessa_e_id_longo_vira_hash() -> None:
    repo = InMemoryRepo()
    long_id = "MSG_" + "X" * 60
    expected_doc_id = build_appwrite_id(long_id)
    assert len(expected_doc_id) == 36
    assert expected_doc_id != long_id

    req = FakeReq(
        body=json.dumps(_payload_upsert(message_id=long_id)),
        query={"token": "tok"},
    )
    status1, data1 = processar_webhook(
        req,
        repo,
        webhook_token="tok",
        allowed_numbers_csv="5511999999999",
        processar_function_id="processar",
    )
    assert status1 == 200
    assert data1["queued"] is True
    assert data1["mensagem_id"] == expected_doc_id
    assert len(repo.executions) == 1

    # Reenvio com o mesmo message_id -> duplicado (409 simulado), sem novo disparo
    status2, data2 = processar_webhook(
        req,
        repo,
        webhook_token="tok",
        allowed_numbers_csv="5511999999999",
        processar_function_id="processar",
    )
    assert status2 == 200
    assert data2 == {"ok": True, "duplicate": True, "mensagem_id": expected_doc_id}
    assert len(repo.executions) == 1
