"""Testes unitários da Appwrite Function processar."""

from __future__ import annotations

import json
from types import SimpleNamespace
from unittest.mock import MagicMock

from domain.entidades import CANCELADO, CONFIRMADO, PENDENTE
from functions.common.gemini_extractor import GeminiExtractor
from functions.processar.processor import processar_mensagem
from tests.functions.fakes import FakeEvolutionClient, InMemoryRepo


def _make_gemini(payload_dict: dict) -> GeminiExtractor:
    fake_client = MagicMock()
    fake_client.models.generate_content.return_value = SimpleNamespace(
        text=json.dumps(payload_dict)
    )
    return GeminiExtractor(client=fake_client, model="gemini-2.5-flash")


def _msg_payload(
    *,
    owner_id: str = "5511999999999",
    mensagem_id: str = "MSG-1",
    texto: str | None = "comprei 3000 laranjas a 2,15 do João Silva",
    audio: bool = False,
) -> dict:
    if audio:
        data = {
            "key": {"remoteJid": f"{owner_id}@s.whatsapp.net", "fromMe": False, "id": mensagem_id},
            "messageType": "audioMessage",
            "message": {"audioMessage": {"mimetype": "audio/ogg; codecs=opus"}},
        }
    else:
        data = {
            "key": {"remoteJid": f"{owner_id}@s.whatsapp.net", "fromMe": False, "id": mensagem_id},
            "messageType": "conversation",
            "message": {"conversation": texto or ""},
        }
    return {
        "owner_id": owner_id,
        "mensagem_id": mensagem_id,
        "message_id": mensagem_id,
        "data": data,
    }


def _seed_base(repo: InMemoryRepo, owner_id: str = "5511999999999") -> None:
    repo.seed(
        "viagem",
        "viagem-1",
        {"owner_id": owner_id, "data": "2026-11-30", "origem": "CEASA", "status": "aberta"},
    )
    repo.seed(
        "parceiro",
        "forn-joao",
        {
            "owner_id": owner_id,
            "tipo": "fornecedor",
            "nome": "João Silva",
            "nome_normalizado": "joao silva",
            "apelidos": ["Seu João"],
        },
    )


def test_processar_extracao_cria_pendentes_e_mensagem_confirmacao_uma_linha() -> None:
    repo = InMemoryRepo()
    _seed_base(repo)
    evo = FakeEvolutionClient()
    gemini = _make_gemini(
        {
            "tipo": "compra",
            "itens": [{"produto": "laranja", "quantidade": 3000, "preco_unit_centavos": 215}],
            "parceiro_nome": "Seu João",
        }
    )

    res = processar_mensagem(
        _msg_payload(mensagem_id="MSG-COMPRA-1"),
        repo,
        evo,
        gemini,
        now_iso="2026-11-30T15:00:00Z",
    )

    assert res["ok"] is True
    assert res["action"] == "pending_created"
    compras = list(repo._tbl("compra").values())
    assert len(compras) == 1
    assert compras[0]["status"] == PENDENTE
    assert compras[0]["quantidade"] == 3000
    assert compras[0]["preco_unit_centavos"] == 215
    assert compras[0]["parceiro_id"] == "forn-joao"
    assert compras[0]["viagem_id"] == "viagem-1"
    assert compras[0]["owner_id"] == "5511999999999"

    conversa = repo.get_conversa("5511999999999")
    assert conversa is not None
    assert conversa["estado"] == "aguardando_confirmacao"
    assert conversa["ultimo_lancamento_raw_id"] == res["lancamento_raw_id"]

    assert len(evo.sent_messages) == 1
    dest, msg = evo.sent_messages[0]
    assert dest == "5511999999999"
    assert "\n" not in msg
    assert "R$ 6.450,00" in msg
    assert "R$ 2,15" in msg
    assert "João Silva" in msg


def test_processar_audio_baixa_midia_e_reexecucao_nao_duplica() -> None:
    repo = InMemoryRepo()
    _seed_base(repo)
    evo = FakeEvolutionClient(audio_bytes=b"fake-ogg")
    gemini = _make_gemini(
        {
            "tipo": "gasto",
            "categoria": "combustivel",
            "valor_centavos": 18500,
            "transcricao": "gastei 185 de diesel",
        }
    )

    payload = _msg_payload(mensagem_id="MSG-AUDIO-1", audio=True)
    res1 = processar_mensagem(payload, repo, evo, gemini, now_iso="2026-11-30T16:00:00Z")
    res2 = processar_mensagem(payload, repo, evo, gemini, now_iso="2026-11-30T16:00:01Z")

    assert res1["ok"] is True
    assert res2["ok"] is True
    assert evo.downloaded_ids == ["MSG-AUDIO-1", "MSG-AUDIO-1"]
    assert len(repo._tbl("gasto")) == 1
    assert len(repo._tbl("lancamento_raw")) == 1
    assert "R$ 185,00" in evo.sent_messages[0][1]


def test_processar_rejeita_float_do_llm() -> None:
    repo = InMemoryRepo()
    _seed_base(repo)
    evo = FakeEvolutionClient()
    gemini = _make_gemini(
        {
            "tipo": "compra",
            "itens": [{"quantidade": 100, "preco_unit_centavos": 215.5}],
            "parceiro_nome": "João Silva",
        }
    )

    res = processar_mensagem(
        _msg_payload(mensagem_id="MSG-FLOAT"),
        repo,
        evo,
        gemini,
        now_iso="2026-11-30T16:00:00Z",
    )

    assert res["ok"] is False
    assert res["error"] == "validation_error"
    assert repo._tbl("compra") == {}
    assert repo._tbl("lancamento_raw") == {}
    assert len(evo.sent_messages) == 1
    assert evo.sent_messages[0][0] == "5511999999999"


def test_processar_sim_confirma_e_desfaz_cancela() -> None:
    repo = InMemoryRepo()
    _seed_base(repo)
    evo = FakeEvolutionClient()
    gemini = _make_gemini(
        {
            "tipo": "compra",
            "itens": [{"quantidade": 100, "preco_unit_centavos": 500}],
            "parceiro_nome": "João Silva",
        }
    )

    # Fluxo SIM
    res1 = processar_mensagem(
        _msg_payload(mensagem_id="MSG-1"), repo, evo, gemini, now_iso="2026-11-30T16:00:00Z"
    )
    doc_id_1 = res1["referencia_ids"][0].split(":", 1)[1]
    res_sim = processar_mensagem(
        _msg_payload(mensagem_id="MSG-SIM", texto="  Sim "),
        repo,
        evo,
        gemini,
        now_iso="2026-11-30T16:01:00Z",
    )
    assert res_sim["action"] == "confirmed"
    assert repo.get_record("compra", doc_id_1)["status"] == CONFIRMADO
    assert repo.get_record("lancamento_raw", res1["lancamento_raw_id"])["status"] == CONFIRMADO
    assert repo.get_conversa("5511999999999")["estado"] == "ociosa"

    # Fluxo DESFAZ
    res2 = processar_mensagem(
        _msg_payload(mensagem_id="MSG-2"), repo, evo, gemini, now_iso="2026-11-30T16:02:00Z"
    )
    doc_id_2 = res2["referencia_ids"][0].split(":", 1)[1]
    res_desfaz = processar_mensagem(
        _msg_payload(mensagem_id="MSG-DESFAZ", texto="desfaz"),
        repo,
        evo,
        gemini,
        now_iso="2026-11-30T16:03:00Z",
    )
    assert res_desfaz["action"] == "cancelled"
    assert repo.get_record("compra", doc_id_2)["status"] == CANCELADO
    assert repo.get_record("lancamento_raw", res2["lancamento_raw_id"])["status"] == CANCELADO
    assert repo.get_conversa("5511999999999")["estado"] == "ociosa"


def test_processar_parceiro_ambiguo_pergunta_sem_adivinhar() -> None:
    repo = InMemoryRepo()
    owner = "5511999999999"
    repo.seed(
        "viagem",
        "viagem-1",
        {"owner_id": owner, "data": "2026-11-30", "origem": "CEASA", "status": "aberta"},
    )
    repo.seed(
        "parceiro",
        "cli-1",
        {
            "owner_id": owner,
            "tipo": "cliente",
            "nome": "Mercado Bom Preco",
            "nome_normalizado": "mercado bom preco",
            "apelidos": [],
        },
    )
    repo.seed(
        "parceiro",
        "cli-2",
        {
            "owner_id": owner,
            "tipo": "cliente",
            "nome": "Mercado Bom Jesus",
            "nome_normalizado": "mercado bom jesus",
            "apelidos": [],
        },
    )

    evo = FakeEvolutionClient()
    gemini = _make_gemini(
        {
            "tipo": "venda",
            "itens": [{"quantidade": 50, "preco_unit_centavos": 400}],
            "parceiro_nome": "Mercado Bom",
        }
    )

    res = processar_mensagem(
        _msg_payload(mensagem_id="MSG-AMB", texto="vendi 50 a 4 reais pro Mercado Bom"),
        repo,
        evo,
        gemini,
        now_iso="2026-11-30T17:00:00Z",
    )

    assert res["ok"] is True
    assert res["action"] == "asked_partner"
    assert repo._tbl("venda") == {}
    assert len(evo.sent_messages) == 1
    assert evo.sent_messages[0][0] == owner
    assert "Mercado Bom" in evo.sent_messages[0][1]


def test_processar_correcao_cancela_pendente_anterior_e_cria_novo() -> None:
    repo = InMemoryRepo()
    _seed_base(repo)
    evo = FakeEvolutionClient()

    fake_client = MagicMock()
    fake_client.models.generate_content.side_effect = [
        SimpleNamespace(
            text=json.dumps(
                {
                    "tipo": "compra",
                    "itens": [{"quantidade": 100, "preco_unit_centavos": 500}],
                    "parceiro_nome": "João Silva",
                }
            )
        ),
        SimpleNamespace(
            text=json.dumps(
                {
                    "tipo": "compra",
                    "itens": [{"quantidade": 200, "preco_unit_centavos": 450}],
                    "parceiro_nome": "João Silva",
                }
            )
        ),
    ]
    gemini = GeminiExtractor(client=fake_client, model="gemini-2.5-flash")

    res1 = processar_mensagem(
        _msg_payload(mensagem_id="MSG-ORIG"),
        repo,
        evo,
        gemini,
        now_iso="2026-11-30T18:00:00Z",
    )
    doc1 = res1["referencia_ids"][0].split(":", 1)[1]

    res2 = processar_mensagem(
        _msg_payload(mensagem_id="MSG-CORR", texto="não, foram 200 a 4,50"),
        repo,
        evo,
        gemini,
        now_iso="2026-11-30T18:01:00Z",
    )
    doc2 = res2["referencia_ids"][0].split(":", 1)[1]

    assert repo.get_record("compra", doc1)["status"] == CANCELADO
    assert repo.get_record("lancamento_raw", res1["lancamento_raw_id"])["status"] == CANCELADO
    assert repo.get_record("compra", doc2)["status"] == PENDENTE
    assert repo.get_conversa("5511999999999")["ultimo_lancamento_raw_id"] == res2["lancamento_raw_id"]
    assert "R$ 900,00" in evo.sent_messages[-1][1]

