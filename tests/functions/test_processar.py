"""Testes unitários da Appwrite Function processar (Blocos 1, 2 e 3)."""

from __future__ import annotations

import json
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from domain.entidades import (
    CANCELADO,
    CONFIRMADO,
    ORIGEM_LANCAMENTO_NORMAL,
    ORIGEM_LANCAMENTO_TRANSFERENCIA,
    PENDENTE,
    VIAGEM_ABERTA,
    VIAGEM_ENCERRADA,
)
from domain.fiado import calcular_fiado
from domain.viagem import calcular_metricas_viagem
from functions.common.gemini_extractor import GeminiExtractor
from functions.processar.processor import (
    ESTADO_AGUARDANDO,
    ESTADO_OCIOSA,
    LIMITE_GASTO_CENTAVOS,
    LIMITE_OPERACAO_CENTAVOS,
    _extrair_alvo_desfaz,
    _normalizar_comando,
    processar_mensagem,
)
from functions.resumo_noturno.summary import (
    _to_compra,
    _to_gasto,
    _to_pagamento,
    _to_perda,
    _to_venda,
)
from tests.functions.fakes import FakeEvolutionClient, InMemoryRepo


def _make_gemini(payload_dict: dict) -> GeminiExtractor:
    fake_client = MagicMock()
    fake_client.models.generate_content.return_value = SimpleNamespace(
        text=json.dumps(payload_dict)
    )
    return GeminiExtractor(client=fake_client, model="gemini-2.5-flash")


def _make_gemini_seq(payloads: list[dict | str]) -> GeminiExtractor:
    fake_client = MagicMock()
    fake_client.models.generate_content.side_effect = [
        SimpleNamespace(text=p if isinstance(p, str) else json.dumps(p))
        for p in payloads
    ]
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
            "key": {
                "remoteJid": f"{owner_id}@s.whatsapp.net",
                "fromMe": False,
                "id": mensagem_id,
            },
            "messageType": "audioMessage",
            "message": {"audioMessage": {"mimetype": "audio/ogg; codecs=opus"}},
        }
    else:
        data = {
            "key": {
                "remoteJid": f"{owner_id}@s.whatsapp.net",
                "fromMe": False,
                "id": mensagem_id,
            },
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
    repo.seed(
        "parceiro",
        "cli-central",
        {
            "owner_id": owner_id,
            "tipo": "cliente",
            "nome": "Mercado Central",
            "nome_normalizado": "mercado central",
            "apelidos": ["Central"],
        },
    )


# ---------------------------------------------------------------------------
# BLOCO 1 — Modelo Otimista Uniforme, Confirmações Naturais, Fora do Padrão,
#           Nunca Perder Pendente, Confirmação por Áudio e pagamento.parceiro_id
# ---------------------------------------------------------------------------


def test_processar_compra_confirma_direto_e_permite_desfaz() -> None:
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
    assert res["action"] == "confirmed_auto"
    compras = list(repo._tbl("compra").values())
    assert len(compras) == 1
    assert compras[0]["status"] == CONFIRMADO
    assert compras[0]["quantidade"] == 3000
    assert compras[0]["preco_unit_centavos"] == 215
    assert compras[0]["parceiro_id"] == "forn-joao"
    assert compras[0]["viagem_id"] == "viagem-1"
    assert compras[0]["owner_id"] == "5511999999999"

    conversa = repo.get_conversa("5511999999999")
    assert conversa is not None
    assert conversa["estado"] == ESTADO_OCIOSA
    assert conversa["ultimo_lancamento_raw_id"] == res["lancamento_raw_id"]

    assert len(evo.sent_messages) == 1
    dest, msg = evo.sent_messages[0]
    assert dest == "5511999999999"
    assert "\n" not in msg
    assert "*Compra registrada!*" in msg
    assert "R$ 6.450,00" in msg
    assert "R$ 2,15" in msg
    assert "João Silva" in msg
    assert "desfaz" in msg
    assert "sim" not in msg.lower()

    # Consultar resumo não cancela a compra e já contabiliza saldo
    res_resumo = processar_mensagem(
        _msg_payload(mensagem_id="MSG-RES-COMPRA", texto="resumo"),
        repo,
        evo,
        gemini,
        now_iso="2026-11-30T15:01:00Z",
    )
    assert res_resumo["action"] == "summary_sent"
    assert "R$ 6.450,00" in evo.sent_messages[-1][1]
    assert "3000 un" in evo.sent_messages[-1][1]

    # Responder 'desfaz' cancela a última compra registrada
    doc_id = res["referencia_ids"][0].split(":", 1)[1]
    res_desfaz = processar_mensagem(
        _msg_payload(mensagem_id="MSG-DESFAZ-COMPRA", texto="desfaz"),
        repo,
        evo,
        gemini,
        now_iso="2026-11-30T15:02:00Z",
    )
    assert res_desfaz["action"] == "cancelled"
    assert repo.get_record("compra", doc_id)["status"] == CANCELADO
    assert repo.get_record("lancamento_raw", res["lancamento_raw_id"])["status"] == CANCELADO
    assert repo.get_conversa("5511999999999")["ultimo_lancamento_raw_id"] == ""

    # Segundo 'desfaz' sem lançamento recente informa sem chamar Gemini
    res_desfaz_2 = processar_mensagem(
        _msg_payload(mensagem_id="MSG-DESFAZ-2", texto="desfaz"),
        repo,
        evo,
        gemini,
        now_iso="2026-11-30T15:03:00Z",
    )
    assert res_desfaz_2["action"] == "nothing_to_cancel"


def test_modelo_otimista_uniforme_todos_cinco_lancamentos_e_pagamento_parceiro_id() -> None:
    repo = InMemoryRepo()
    _seed_base(repo)
    evo = FakeEvolutionClient()

    # 1. Compra (200 un)
    g_compra = _make_gemini(
        {
            "tipo": "compra",
            "itens": [{"produto": "laranja", "quantidade": 200, "preco_unit_centavos": 200}],
            "parceiro_nome": "Seu João",
        }
    )
    r1 = processar_mensagem(
        _msg_payload(mensagem_id="M1"), repo, evo, g_compra, now_iso="2026-11-30T15:00:00Z"
    )
    assert r1["action"] == "confirmed_auto"
    assert repo.get_record("compra", r1["referencia_ids"][0].split(":", 1)[1])["status"] == CONFIRMADO

    # 2. Venda (50 un, deixando 150 em estoque)
    g_venda = _make_gemini(
        {
            "tipo": "venda",
            "itens": [{"quantidade": 50, "preco_unit_centavos": 400}],
            "parceiro_nome": "Mercado Central",
        }
    )
    r2 = processar_mensagem(
        _msg_payload(mensagem_id="M2", texto="vendi 50 a 4 pro Central"),
        repo,
        evo,
        g_venda,
        now_iso="2026-11-30T15:01:00Z",
    )
    assert r2["action"] == "confirmed_auto"
    assert repo.get_record("venda", r2["referencia_ids"][0].split(":", 1)[1])["status"] == CONFIRMADO
    assert "*Venda registrada!*" in evo.sent_messages[-1][1]
    assert "desfaz" in evo.sent_messages[-1][1]
    assert "\n" not in evo.sent_messages[-1][1]

    # 3. Gasto operacional
    g_gasto = _make_gemini(
        {"tipo": "gasto", "categoria": "combustivel", "valor_centavos": 18000}
    )
    r3 = processar_mensagem(
        _msg_payload(mensagem_id="M3", texto="gastei 180 de diesel"),
        repo,
        evo,
        g_gasto,
        now_iso="2026-11-30T15:02:00Z",
    )
    assert r3["action"] == "confirmed_auto"
    assert repo.get_record("gasto", r3["referencia_ids"][0].split(":", 1)[1])["status"] == CONFIRMADO

    # 4. Perda (10 un, deixando 140 em estoque)
    g_perda = _make_gemini(
        {"tipo": "perda", "itens": [{"quantidade": 10}], "motivo": "estragadas"}
    )
    r4 = processar_mensagem(
        _msg_payload(mensagem_id="M4", texto="perdi 10 estragadas"),
        repo,
        evo,
        g_perda,
        now_iso="2026-11-30T15:03:00Z",
    )
    assert r4["action"] == "confirmed_auto"
    assert repo.get_record("perda", r4["referencia_ids"][0].split(":", 1)[1])["status"] == CONFIRMADO
    assert "*Perda registrada!*" in evo.sent_messages[-1][1]

    # 5. Pagamento com parceiro_nome -> salva parceiro_id resolvido
    g_pag = _make_gemini(
        {"tipo": "pagamento", "valor_centavos": 50000, "parceiro_nome": "Central"}
    )
    r5 = processar_mensagem(
        _msg_payload(mensagem_id="M5", texto="recebi 500 do Central"),
        repo,
        evo,
        g_pag,
        now_iso="2026-11-30T15:04:00Z",
    )
    assert r5["action"] == "confirmed_auto"
    pag_doc = repo.get_record("pagamento", r5["referencia_ids"][0].split(":", 1)[1])
    assert pag_doc["status"] == CONFIRMADO
    assert pag_doc["parceiro_id"] == "cli-central"
    assert "*Pagamento registrado!*" in evo.sent_messages[-1][1]
    assert "Mercado Central" in evo.sent_messages[-1][1]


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
    assert res1["action"] == "confirmed_auto"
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


@pytest.mark.parametrize(
    "confirm_text",
    ["  Sim ", "👍", "👍🏻", "beleza", "blz", "pode lançar", "isso mesmo", "fechado", "manda", "positivo"],
)
def test_confirmacoes_naturais_e_emoji_confirmam_pendente_fora_padrao(confirm_text: str) -> None:
    repo = InMemoryRepo()
    _seed_base(repo)
    evo = FakeEvolutionClient()
    gemini = _make_gemini(
        {
            "tipo": "gasto",
            "categoria": "combustivel",
            "valor_centavos": LIMITE_GASTO_CENTAVOS + 100_000,
        }
    )

    res1 = processar_mensagem(
        _msg_payload(mensagem_id="MSG-ALTO", texto="gastei 6000 de diesel"),
        repo,
        evo,
        gemini,
        now_iso="2026-11-30T16:00:00Z",
    )
    assert res1["action"] == "pending_created"
    assert "\n" not in res1["message"]
    doc_id = res1["referencia_ids"][0].split(":", 1)[1]
    assert repo.get_record("gasto", doc_id)["status"] == PENDENTE

    res_conf = processar_mensagem(
        _msg_payload(mensagem_id="MSG-CONF", texto=confirm_text),
        repo,
        evo,
        gemini,
        now_iso="2026-11-30T16:01:00Z",
    )
    assert res_conf["action"] == "confirmed"
    assert repo.get_record("gasto", doc_id)["status"] == CONFIRMADO
    assert repo.get_conversa("5511999999999")["estado"] == ESTADO_OCIOSA


def test_normalizar_comando_emoji_com_texto_longo_nao_vira_sim() -> None:
    assert _normalizar_comando("👍") == "sim"
    assert _normalizar_comando("👍🏻") == "sim"
    assert _normalizar_comando("👍 comprei 10 caixas") != "sim"


def test_valor_fora_padrao_limite_operacao_e_desvio_30_porcento() -> None:
    repo = InMemoryRepo()
    _seed_base(repo)
    evo = FakeEvolutionClient()

    # 1. Venda acima de R$ 50.000 -> PENDENTE + desfaz cancela
    g_alto = _make_gemini(
        {
            "tipo": "venda",
            "itens": [{"quantidade": 10000, "preco_unit_centavos": 600}],
            "parceiro_nome": "Mercado Central",
        }
    )
    assert 10000 * 600 > LIMITE_OPERACAO_CENTAVOS
    res_alto = processar_mensagem(
        _msg_payload(mensagem_id="M-ALTO", texto="vendi 10000 a 6 pro Central"),
        repo,
        evo,
        g_alto,
        now_iso="2026-11-30T16:00:00Z",
    )
    assert res_alto["action"] == "pending_created"
    assert "\n" not in res_alto["message"]
    doc_alto = res_alto["referencia_ids"][0].split(":", 1)[1]
    assert repo.get_record("venda", doc_alto)["status"] == PENDENTE

    res_desfaz = processar_mensagem(
        _msg_payload(mensagem_id="M-DESF", texto="desfaz"),
        repo,
        evo,
        g_alto,
        now_iso="2026-11-30T16:01:00Z",
    )
    assert res_desfaz["action"] == "cancelled"
    assert repo.get_record("venda", doc_alto)["status"] == CANCELADO

    # 2. Seed de venda confirmada a R$ 4,00 (400 centavos)
    repo.seed(
        "venda",
        "v-base",
        {
            "owner_id": "5511999999999",
            "viagem_id": "viagem-1",
            "parceiro_id": "cli-central",
            "quantidade": 100,
            "preco_unit_centavos": 400,
            "valor_pago_centavos": 40000,
            "status": CONFIRMADO,
        },
    )

    # 2a. Preço dentro de 30% (R$ 5,00 -> +25%) confirma direto
    g_ok = _make_gemini(
        {
            "tipo": "venda",
            "itens": [{"quantidade": 20, "preco_unit_centavos": 500}],
            "parceiro_nome": "Mercado Central",
        }
    )
    res_ok = processar_mensagem(
        _msg_payload(mensagem_id="M-25PCT", texto="vendi 20 a 5 pro Central"),
        repo,
        evo,
        g_ok,
        now_iso="2026-11-30T16:02:00Z",
    )
    assert res_ok["action"] == "confirmed_auto"

    # 2b. Preço com desvio > 30% da média (média atual ~417 -> R$ 8,00 = 800) exige confirmação
    g_desvio = _make_gemini(
        {
            "tipo": "venda",
            "itens": [{"quantidade": 10, "preco_unit_centavos": 800}],
            "parceiro_nome": "Mercado Central",
        }
    )
    res_desvio = processar_mensagem(
        _msg_payload(mensagem_id="M-DESVIO", texto="vendi 10 a 8 pro Central"),
        repo,
        evo,
        g_desvio,
        now_iso="2026-11-30T16:03:00Z",
    )
    assert res_desvio["action"] == "pending_created"
    assert "\n" not in res_desvio["message"]
    assert "Atenção" in res_desvio["message"]


def test_aguardando_nunca_perde_pendente_em_ajuda_resumo_ou_fala_casual() -> None:
    repo = InMemoryRepo()
    _seed_base(repo)
    evo = FakeEvolutionClient()
    gemini = _make_gemini_seq(
        [
            {"tipo": "gasto", "categoria": "combustivel", "valor_centavos": 600_000},
            {"tipo": "desconhecido"},
            "{json invalido",
        ]
    )

    res1 = processar_mensagem(
        _msg_payload(mensagem_id="M-PEND", texto="gastei 6000 de diesel"),
        repo,
        evo,
        gemini,
        now_iso="2026-11-30T17:00:00Z",
    )
    assert res1["action"] == "pending_created"
    raw_id = res1["lancamento_raw_id"]
    gasto_id = res1["referencia_ids"][0].split(":", 1)[1]

    # Pedir resumo não cancela pendente
    res_resumo = processar_mensagem(
        _msg_payload(mensagem_id="M-RES", texto="resumo"),
        repo,
        evo,
        gemini,
        now_iso="2026-11-30T17:01:00Z",
    )
    assert res_resumo["action"] == "summary_sent"
    assert repo.get_record("gasto", gasto_id)["status"] == PENDENTE
    assert repo.get_conversa("5511999999999")["estado"] == ESTADO_AGUARDANDO

    # Pedir ajuda não cancela pendente
    res_ajuda = processar_mensagem(
        _msg_payload(mensagem_id="M-AJUDA", texto="ajuda"),
        repo,
        evo,
        gemini,
        now_iso="2026-11-30T17:02:00Z",
    )
    assert res_ajuda["action"] == "guide_sent"
    assert repo.get_record("gasto", gasto_id)["status"] == PENDENTE

    # Texto livre desconhecido não cancela pendente e avisa
    res_casual = processar_mensagem(
        _msg_payload(mensagem_id="M-CASUAL", texto="peraí tô estacionando"),
        repo,
        evo,
        gemini,
        now_iso="2026-11-30T17:03:00Z",
    )
    assert res_casual["action"] == "pending_reminder"
    assert repo.get_record("gasto", gasto_id)["status"] == PENDENTE
    assert repo.get_conversa("5511999999999")["ultimo_lancamento_raw_id"] == raw_id
    assert "aguardando sua resposta" in evo.sent_messages[-1][1]

    # Erro de validação no texto livre também mantém pendente vivo
    res_err = processar_mensagem(
        _msg_payload(mensagem_id="M-ERR", texto="asdfgh"),
        repo,
        evo,
        gemini,
        now_iso="2026-11-30T17:04:00Z",
    )
    assert res_err["action"] == "pending_reminder"
    assert repo.get_record("gasto", gasto_id)["status"] == PENDENTE

    # Agora confirma com sim -> confirma o gasto original!
    res_sim = processar_mensagem(
        _msg_payload(mensagem_id="M-SIM", texto="sim"),
        repo,
        evo,
        gemini,
        now_iso="2026-11-30T17:05:00Z",
    )
    assert res_sim["action"] == "confirmed"
    assert repo.get_record("gasto", gasto_id)["status"] == CONFIRMADO


def test_aguardando_confirmacao_cancelamento_consulta_e_correcao_por_audio() -> None:
    repo = InMemoryRepo()
    _seed_base(repo)
    evo = FakeEvolutionClient()
    gemini = _make_gemini_seq(
        [
            # 1. Cria pendente (gasto > 5000)
            {"tipo": "gasto", "categoria": "combustivel", "valor_centavos": 600_000},
            # 2. Áudio consulta -> mantém pendente
            {"tipo": "consulta"},
            # 3. Áudio ajuda -> mantém pendente
            {"tipo": "ajuda"},
            # 4. Áudio desconhecido -> mantém pendente
            {"tipo": "desconhecido"},
            # 5. Áudio confirmar -> confirma pendente!
            {"tipo": "confirmar"},
            # 6. Cria novo pendente
            {"tipo": "gasto", "categoria": "combustivel", "valor_centavos": 700_000},
            # 7. Áudio cancelar -> cancela pendente!
            {"tipo": "cancelar"},
            # 8. Cria terceiro pendente
            {"tipo": "gasto", "categoria": "combustivel", "valor_centavos": 800_000},
            # 9. Áudio com novo lançamento válido -> cancela anterior e registra novo!
            {"tipo": "gasto", "categoria": "combustivel", "valor_centavos": 25000},
        ]
    )

    r1 = processar_mensagem(
        _msg_payload(mensagem_id="A1", texto="gastei 6000 de diesel"),
        repo,
        evo,
        gemini,
        now_iso="2026-11-30T17:00:00Z",
    )
    g1 = r1["referencia_ids"][0].split(":", 1)[1]
    assert repo.get_record("gasto", g1)["status"] == PENDENTE

    r_cons = processar_mensagem(
        _msg_payload(mensagem_id="A2", audio=True), repo, evo, gemini, now_iso="2026-11-30T17:01:00Z"
    )
    assert r_cons["action"] == "summary_sent"
    assert repo.get_record("gasto", g1)["status"] == PENDENTE

    r_ajuda = processar_mensagem(
        _msg_payload(mensagem_id="A3", audio=True), repo, evo, gemini, now_iso="2026-11-30T17:02:00Z"
    )
    assert r_ajuda["action"] == "guide_sent"
    assert repo.get_record("gasto", g1)["status"] == PENDENTE

    r_desc = processar_mensagem(
        _msg_payload(mensagem_id="A4", audio=True), repo, evo, gemini, now_iso="2026-11-30T17:03:00Z"
    )
    assert r_desc["action"] == "pending_reminder"
    assert repo.get_record("gasto", g1)["status"] == PENDENTE

    r_conf = processar_mensagem(
        _msg_payload(mensagem_id="A5", audio=True), repo, evo, gemini, now_iso="2026-11-30T17:04:00Z"
    )
    assert r_conf["action"] == "confirmed"
    assert repo.get_record("gasto", g1)["status"] == CONFIRMADO

    # Segundo pendente cancelado por áudio
    r6 = processar_mensagem(
        _msg_payload(mensagem_id="A6", texto="gastei 7000"), repo, evo, gemini, now_iso="2026-11-30T17:05:00Z"
    )
    g2 = r6["referencia_ids"][0].split(":", 1)[1]
    r7 = processar_mensagem(
        _msg_payload(mensagem_id="A7", audio=True), repo, evo, gemini, now_iso="2026-11-30T17:06:00Z"
    )
    assert r7["action"] == "cancelled"
    assert repo.get_record("gasto", g2)["status"] == CANCELADO

    # Terceiro pendente corrigido por áudio com novo lançamento
    r8 = processar_mensagem(
        _msg_payload(mensagem_id="A8", texto="gastei 8000"), repo, evo, gemini, now_iso="2026-11-30T17:07:00Z"
    )
    g3 = r8["referencia_ids"][0].split(":", 1)[1]
    r9 = processar_mensagem(
        _msg_payload(mensagem_id="A9", audio=True), repo, evo, gemini, now_iso="2026-11-30T17:08:00Z"
    )
    g4 = r9["referencia_ids"][0].split(":", 1)[1]
    assert r9["action"] == "confirmed_auto"
    assert repo.get_record("gasto", g3)["status"] == CANCELADO
    assert repo.get_record("gasto", g4)["status"] == CONFIRMADO


def test_processar_correcao_texto_cancela_pendente_anterior_e_cria_novo() -> None:
    repo = InMemoryRepo()
    _seed_base(repo)
    evo = FakeEvolutionClient()
    gemini = _make_gemini_seq(
        [
            # Fora do padrão (> R$ 50.000) -> fica PENDENTE
            {
                "tipo": "venda",
                "itens": [{"quantidade": 10000, "preco_unit_centavos": 600}],
                "parceiro_nome": "Mercado Central",
            },
            # Correção real -> cancela anterior e confirma a nova
            {
                "tipo": "venda",
                "itens": [{"quantidade": 200, "preco_unit_centavos": 450}],
                "parceiro_nome": "Mercado Central",
            },
        ]
    )

    res1 = processar_mensagem(
        _msg_payload(mensagem_id="MSG-ORIG", texto="vendi 10000 a 6 pro Central"),
        repo,
        evo,
        gemini,
        now_iso="2026-11-30T18:00:00Z",
    )
    assert res1["action"] == "pending_created"
    doc1 = res1["referencia_ids"][0].split(":", 1)[1]

    res2 = processar_mensagem(
        _msg_payload(mensagem_id="MSG-CORR", texto="não, foram 200 a 4,50"),
        repo,
        evo,
        gemini,
        now_iso="2026-11-30T18:01:00Z",
    )
    doc2 = res2["referencia_ids"][0].split(":", 1)[1]

    assert repo.get_record("venda", doc1)["status"] == CANCELADO
    assert repo.get_record("lancamento_raw", res1["lancamento_raw_id"])["status"] == CANCELADO
    assert repo.get_record("venda", doc2)["status"] == CONFIRMADO
    assert repo.get_conversa("5511999999999")["ultimo_lancamento_raw_id"] == res2["lancamento_raw_id"]
    assert "R$ 900,00" in evo.sent_messages[-1][1]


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


def test_processar_rascunho_parceiro_informado_e_autocadastro() -> None:
    repo = InMemoryRepo()
    _seed_base(repo)
    evo = FakeEvolutionClient()
    gemini = _make_gemini(
        {
            "tipo": "compra",
            "itens": [{"quantidade": 100, "preco_unit_centavos": 215}],
            "parceiro_nome": None,
        }
    )

    # 1. Envia compra sem fornecedor -> pergunta nome e salva rascunho
    res1 = processar_mensagem(
        _msg_payload(mensagem_id="MSG-R1", texto="Comprei 100 caixas a 2,15"),
        repo,
        evo,
        gemini,
        now_iso="2026-12-05T02:02:00Z",
    )
    assert res1["action"] == "asked_partner"
    assert "fornecedor" in evo.sent_messages[-1][1]

    # 2. Responde com nome novo -> pergunta se quer cadastrar
    res2 = processar_mensagem(
        _msg_payload(mensagem_id="MSG-R2", texto="Seu Madruga"),
        repo,
        evo,
        gemini,
        now_iso="2026-12-05T02:02:10Z",
    )
    assert res2["action"] == "asked_partner"
    assert "cadastrar" in evo.sent_messages[-1][1]

    # 3. Responde 'sim' -> cadastra Seu Madruga e já registra a compra confirmada
    res3 = processar_mensagem(
        _msg_payload(mensagem_id="MSG-R3", texto="sim"),
        repo,
        evo,
        gemini,
        now_iso="2026-12-05T02:02:20Z",
    )
    assert res3["action"] == "confirmed_auto"
    assert "Seu Madruga" in evo.sent_messages[-1][1]
    assert "R$ 215,00" in evo.sent_messages[-1][1]
    assert "desfaz" in evo.sent_messages[-1][1]
    parceiros = repo.list_parceiros("5511999999999")
    assert any(p["nome"] == "Seu Madruga" for p in parceiros)
    compras = list(repo._tbl("compra").values())
    assert len(compras) == 1
    assert compras[0]["status"] == CONFIRMADO


# ---------------------------------------------------------------------------
# BLOCO 2 — Ciclo de Viagem, D1/D6, Card Rico e Comandos Gemini/Diretos
# ---------------------------------------------------------------------------


def test_processar_comandos_guia_e_resumo_rico_sem_chamar_gemini() -> None:
    repo = InMemoryRepo()
    owner = "5511999999999"
    repo.seed(
        "viagem",
        "viagem-1",
        {
            "owner_id": owner,
            "data": "2026-11-30",
            "origem": "CEASA",
            "produto": "Laranja",
            "unidade": "cx",
            "status": "aberta",
        },
    )
    repo.seed(
        "compra",
        "c-conf",
        {
            "owner_id": owner,
            "viagem_id": "viagem-1",
            "parceiro_id": "forn-joao",
            "quantidade": 100,
            "preco_unit_centavos": 200,
            "status": CONFIRMADO,
        },
    )
    repo.seed(
        "venda",
        "v-conf",
        {
            "owner_id": owner,
            "viagem_id": "viagem-1",
            "parceiro_id": "cli-central",
            "quantidade": 40,
            "preco_unit_centavos": 300,
            "valor_pago_centavos": 7000,
            "status": CONFIRMADO,
        },
    )
    repo.seed(
        "gasto",
        "g-conf",
        {
            "owner_id": owner,
            "viagem_id": "viagem-1",
            "categoria": "diesel",
            "valor_centavos": 4000,
            "status": CONFIRMADO,
        },
    )

    evo = FakeEvolutionClient()
    fake_client = MagicMock()
    gemini = GeminiExtractor(client=fake_client, model="gemini-3.5-flash-lite")

    res_oi = processar_mensagem(
        _msg_payload(mensagem_id="MSG-OI", texto="Oi"),
        repo,
        evo,
        gemini,
        now_iso="2026-12-05T02:00:00Z",
    )
    assert res_oi["action"] == "guide_sent"
    guia = evo.sent_messages[-1][1]
    assert "🚚 *Carga — Assistente de Viagem*" in guia
    assert "🛒 *Compra*" in guia
    assert "💰 *Venda*" in guia
    assert "⛽ *Gasto*" in guia
    assert "`nova viagem" in guia
    assert "`encerrar viagem`" in guia
    assert "`reabrir viagem`" in guia
    assert "📊 `resumo`" in guia

    res_resumo = processar_mensagem(
        _msg_payload(mensagem_id="MSG-RES", texto="resumo"),
        repo,
        evo,
        gemini,
        now_iso="2026-12-05T02:01:00Z",
    )
    assert res_resumo["action"] == "summary_sent"
    msg_resumo = evo.sent_messages[-1][1]
    assert "📊 *Resumo da viagem (CEASA)*" in msg_resumo
    assert "2026-11-30" in msg_resumo
    assert "*Laranja*" in msg_resumo
    assert "100 cx" in msg_resumo
    assert "R$ 200,00" in msg_resumo
    assert "R$ 40,00" in msg_resumo
    assert "40 cx" in msg_resumo
    assert "R$ 120,00" in msg_resumo
    assert "recebido R$ 70,00 | fiado R$ 50,00" in msg_resumo
    assert "*60 cx*" in msg_resumo
    assert "custo R$ 120,00" in msg_resumo
    assert "*Caixa parcial:*" in msg_resumo
    # lucro = 12000 - 20000 - 4000 = -12000; empate = 12000 / 60 = 200 (R$ 2,00/cx)
    assert "↳ _empata vendendo o restante a R$ 2,00/cx_" in msg_resumo
    assert fake_client.models.generate_content.call_count == 0


def test_resumo_sem_viagem_aberta_mostra_apenas_hoje_brt() -> None:
    repo = InMemoryRepo()
    owner = "5511999999999"
    # Hoje em BRT (2026-11-30 12:00 BRT = 2026-11-30T15:00:00+00:00)
    repo.seed(
        "gasto",
        "g-hoje",
        {
            "owner_id": owner,
            "viagem_id": None,
            "categoria": "pneu",
            "valor_centavos": 30000,
            "status": CONFIRMADO,
            "$createdAt": "2026-11-30T15:00:00+00:00",
        },
    )
    # Ontem em BRT (2026-11-29 22:00 BRT = 2026-11-30T01:00:00+00:00) -> ignorado!
    repo.seed(
        "gasto",
        "g-ontem",
        {
            "owner_id": owner,
            "viagem_id": None,
            "categoria": "ipva",
            "valor_centavos": 90000,
            "status": CONFIRMADO,
            "$createdAt": "2026-11-30T01:00:00+00:00",
        },
    )
    evo = FakeEvolutionClient()
    fake_client = MagicMock()
    gemini = GeminiExtractor(client=fake_client, model="gemini-2.5-flash")

    res = processar_mensagem(
        _msg_payload(mensagem_id="M-RES-SEM", texto="resumo"),
        repo,
        evo,
        gemini,
        now_iso="2026-11-30T22:00:00Z",
    )
    assert res["action"] == "summary_sent"
    msg = evo.sent_messages[-1][1]
    assert "Nenhuma viagem aberta no momento" in msg
    assert "R$ 300,00" in msg
    assert "R$ 900,00" not in msg
    assert fake_client.models.generate_content.call_count == 0


def test_ciclo_viagem_abrir_encerrar_reabrir_e_data_brt() -> None:
    repo = InMemoryRepo()
    owner = "5511999999999"
    evo = FakeEvolutionClient()
    fake_client = MagicMock()
    gemini = GeminiExtractor(client=fake_client, model="gemini-2.5-flash")

    # 1. Encerrar sem viagem aberta
    r0 = processar_mensagem(
        _msg_payload(mensagem_id="V0", texto="encerrar viagem"),
        repo,
        evo,
        gemini,
        now_iso="2026-12-01T01:00:00Z",  # 2026-11-30 22:00 BRT!
    )
    assert r0["action"] == "no_open_trip"
    assert "Não há nenhuma viagem aberta" in evo.sent_messages[-1][1]

    # 2. Abrir viagem sem origem -> usa data/origem BRT ("Viagem 30/11", "2026-11-30")
    r1 = processar_mensagem(
        _msg_payload(mensagem_id="V1", texto="nova viagem"),
        repo,
        evo,
        gemini,
        now_iso="2026-12-01T01:00:00Z",
    )
    assert r1["action"] == "trip_opened"
    v1 = repo.get_viagem_aberta(owner)
    assert v1 is not None
    assert v1["data"] == "2026-11-30"
    assert v1["origem"] == "Viagem 30/11"
    assert v1["status"] == VIAGEM_ABERTA
    assert "🚚 *Viagem aberta!*" in evo.sent_messages[-1][1]

    # 3. Tentar reabrir enquanto já há viagem aberta
    r_reab_fail = processar_mensagem(
        _msg_payload(mensagem_id="V-REAB-FAIL", texto="reabrir viagem"),
        repo,
        evo,
        gemini,
        now_iso="2026-12-01T01:05:00Z",
    )
    assert r_reab_fail["action"] == "trip_already_open"
    assert "Viagem 30/11" in evo.sent_messages[-1][1]

    # 4. Abrir nova viagem (Petrolina) com outra aberta -> pede confirmação encerrar_e_abrir
    r2 = processar_mensagem(
        _msg_payload(mensagem_id="V2", texto="abrir viagem Petrolina"),
        repo,
        evo,
        gemini,
        now_iso="2026-12-01T15:00:00Z",
    )
    assert r2["action"] == "asked_close_and_open"
    assert "Petrolina" in evo.sent_messages[-1][1]

    r2_sim = processar_mensagem(
        _msg_payload(mensagem_id="V2-SIM", texto="sim"),
        repo,
        evo,
        gemini,
        now_iso="2026-12-01T15:01:00Z",
    )
    assert r2_sim["action"] == "trip_opened"
    assert repo.get_record("viagem", v1["$id"])["status"] == VIAGEM_ENCERRADA
    v2 = repo.get_viagem_aberta(owner)
    assert v2 is not None
    assert v2["origem"] == "Petrolina"
    assert v2["data"] == "2026-12-01"

    # Seed estoque + fiado na v2 para testar alertas no encerramento
    repo.seed(
        "compra",
        "c-v2",
        {
            "owner_id": owner,
            "viagem_id": v2["$id"],
            "parceiro_id": "forn-1",
            "quantidade": 100,
            "preco_unit_centavos": 200,
            "status": CONFIRMADO,
        },
    )
    repo.seed(
        "venda",
        "vd-v2",
        {
            "owner_id": owner,
            "viagem_id": v2["$id"],
            "parceiro_id": "cli-1",
            "quantidade": 50,
            "preco_unit_centavos": 400,
            "valor_pago_centavos": 10000,
            "status": CONFIRMADO,
        },
    )

    # 5. Encerrar viagem -> mostra alertas de estoque e fiado -> confirma com 👍
    r3 = processar_mensagem(
        _msg_payload(mensagem_id="V3", texto="encerrar viagem"),
        repo,
        evo,
        gemini,
        now_iso="2026-12-01T20:00:00Z",
    )
    assert r3["action"] == "asked_close_trip"
    msg_fechar = evo.sent_messages[-1][1]
    assert "50 un" in msg_fechar
    assert "R$ 100,00" in msg_fechar
    assert "Fiado" in msg_fechar

    r3_sim = processar_mensagem(
        _msg_payload(mensagem_id="V3-SIM", texto="👍"),
        repo,
        evo,
        gemini,
        now_iso="2026-12-01T20:01:00Z",
    )
    assert r3_sim["action"] == "trip_closed"
    assert repo.get_record("viagem", v2["$id"])["status"] == VIAGEM_ENCERRADA
    assert "🏁 *Viagem encerrada!*" in evo.sent_messages[-1][1]
    assert "`reabrir viagem`" in evo.sent_messages[-1][1]
    assert repo.get_viagem_aberta(owner) is None

    # 6. Reabrir viagem -> reabre a última encerrada (v2 - Petrolina)
    r4 = processar_mensagem(
        _msg_payload(mensagem_id="V4", texto="reabrir viagem"),
        repo,
        evo,
        gemini,
        now_iso="2026-12-01T20:05:00Z",
    )
    assert r4["action"] == "trip_reopened"
    assert r4["viagem_id"] == v2["$id"]
    assert repo.get_viagem_aberta(owner)["$id"] == v2["$id"]
    assert "🔓 *Viagem reaberta!*" in evo.sent_messages[-1][1]
    assert fake_client.models.generate_content.call_count == 0


def test_comandos_gemini_audio_viagem_consulta_ajuda_desconhecido() -> None:
    repo = InMemoryRepo()
    owner = "5511999999999"
    evo = FakeEvolutionClient()
    gemini = _make_gemini_seq(
        [
            {"tipo": "abrir_viagem", "origem": "Juazeiro"},
            {"tipo": "consulta"},
            {"tipo": "ajuda"},
            {"tipo": "desconhecido"},
            {"tipo": "encerrar_viagem"},
            {"tipo": "confirmar"},
            {"tipo": "reabrir_viagem"},
        ]
    )

    r1 = processar_mensagem(
        _msg_payload(mensagem_id="G1", audio=True), repo, evo, gemini, now_iso="2026-12-02T15:00:00Z"
    )
    assert r1["action"] == "trip_opened"
    assert repo.get_viagem_aberta(owner)["origem"] == "Juazeiro"

    r2 = processar_mensagem(
        _msg_payload(mensagem_id="G2", audio=True), repo, evo, gemini, now_iso="2026-12-02T15:01:00Z"
    )
    assert r2["action"] == "summary_sent"

    r3 = processar_mensagem(
        _msg_payload(mensagem_id="G3", audio=True), repo, evo, gemini, now_iso="2026-12-02T15:02:00Z"
    )
    assert r3["action"] == "guide_sent"

    r4 = processar_mensagem(
        _msg_payload(mensagem_id="G4", audio=True), repo, evo, gemini, now_iso="2026-12-02T15:03:00Z"
    )
    assert r4["action"] == "unknown_intent"
    assert "ajuda" in evo.sent_messages[-1][1]

    r5 = processar_mensagem(
        _msg_payload(mensagem_id="G5", audio=True), repo, evo, gemini, now_iso="2026-12-02T15:04:00Z"
    )
    assert r5["action"] == "asked_close_trip"

    r6 = processar_mensagem(
        _msg_payload(mensagem_id="G6", audio=True), repo, evo, gemini, now_iso="2026-12-02T15:05:00Z"
    )
    assert r6["action"] == "trip_closed"
    assert repo.get_viagem_aberta(owner) is None

    r7 = processar_mensagem(
        _msg_payload(mensagem_id="G7", audio=True), repo, evo, gemini, now_iso="2026-12-02T15:06:00Z"
    )
    assert r7["action"] == "trip_reopened"
    assert repo.get_viagem_aberta(owner)["origem"] == "Juazeiro"


def test_politica_d1_compra_sem_viagem_abre_auto_e_desfaz_encerra_viagem() -> None:
    repo = InMemoryRepo()
    owner = "5511999999999"
    repo.seed(
        "parceiro",
        "forn-joao",
        {
            "owner_id": owner,
            "tipo": "fornecedor",
            "nome": "João Silva",
            "nome_normalizado": "joao silva",
            "apelidos": ["Seu João"],
        },
    )
    evo = FakeEvolutionClient()
    gemini = _make_gemini(
        {
            "tipo": "compra",
            "itens": [{"produto": "manga", "quantidade": 100, "preco_unit_centavos": 300}],
            "parceiro_nome": "Seu João",
            "unidade": "cx",
        }
    )

    res = processar_mensagem(
        _msg_payload(mensagem_id="AUTO-1", texto="comprei 100 caixas de manga a 3 do Seu João"),
        repo,
        evo,
        gemini,
        now_iso="2026-12-03T15:00:00Z",
    )
    assert res["action"] == "confirmed_auto"
    viagem = repo.get_viagem_aberta(owner)
    assert viagem is not None
    assert viagem["origem"] == "Viagem 03/12"
    assert viagem["produto"] == "manga"
    assert viagem["unidade"] == "cx"

    raw_doc = repo.get_record("lancamento_raw", res["lancamento_raw_id"])
    assert json.loads(raw_doc["json_llm"])["_viagem_auto_id"] == viagem["$id"]

    # Desfaz cancela a compra E encerra a viagem auto-aberta!
    res_desfaz = processar_mensagem(
        _msg_payload(mensagem_id="AUTO-DESFAZ", texto="desfaz"),
        repo,
        evo,
        gemini,
        now_iso="2026-12-03T15:01:00Z",
    )
    assert res_desfaz["action"] == "cancelled"
    compra_id = res["referencia_ids"][0].split(":", 1)[1]
    assert repo.get_record("compra", compra_id)["status"] == CANCELADO
    assert repo.get_record("viagem", viagem["$id"])["status"] == VIAGEM_ENCERRADA
    assert repo.get_viagem_aberta(owner) is None


def test_politica_d1_d6_gasto_geral_gasto_sem_viagem_venda_perda_pagamento() -> None:
    repo = InMemoryRepo()
    owner = "5511999999999"
    repo.seed(
        "parceiro",
        "cli-central",
        {
            "owner_id": owner,
            "tipo": "cliente",
            "nome": "Mercado Central",
            "nome_normalizado": "mercado central",
            "apelidos": ["Central"],
        },
    )
    evo = FakeEvolutionClient()

    # 1. Venda sem viagem aberta -> recusa educadamente
    g_venda = _make_gemini(
        {
            "tipo": "venda",
            "itens": [{"quantidade": 20, "preco_unit_centavos": 500}],
            "parceiro_nome": "Central",
        }
    )
    rv = processar_mensagem(
        _msg_payload(mensagem_id="D-V1", texto="vendi 20 a 5 pro Central"),
        repo,
        evo,
        g_venda,
        now_iso="2026-12-03T15:00:00Z",
    )
    assert rv["action"] == "no_open_trip"
    assert repo._tbl("venda") == {}

    # 2. Perda sem viagem aberta -> recusa educadamente
    g_perda = _make_gemini({"tipo": "perda", "itens": [{"quantidade": 5}], "motivo": "quebra"})
    rp = processar_mensagem(
        _msg_payload(mensagem_id="D-P1", texto="perdi 5"),
        repo,
        evo,
        g_perda,
        now_iso="2026-12-03T15:01:00Z",
    )
    assert rp["action"] == "no_open_trip"
    assert repo._tbl("perda") == {}

    # 3. Pagamento sem viagem aberta -> funciona e salva parceiro_id
    g_pag = _make_gemini({"tipo": "pagamento", "valor_centavos": 30000, "parceiro_nome": "Central"})
    rpag = processar_mensagem(
        _msg_payload(mensagem_id="D-PAG", texto="recebi 300 do Central"),
        repo,
        evo,
        g_pag,
        now_iso="2026-12-03T15:02:00Z",
    )
    assert rpag["action"] == "confirmed_auto"
    pag_doc = repo.get_record("pagamento", rpag["referencia_ids"][0].split(":", 1)[1])
    assert pag_doc["parceiro_id"] == "cli-central"
    assert pag_doc["status"] == CONFIRMADO

    # 4. Gasto operacional sem viagem -> pergunta 1/destino vs 2/geral -> escolhe "2" (gasto geral)
    g_diesel = _make_gemini({"tipo": "gasto", "categoria": "combustivel", "valor_centavos": 15000})
    rg1 = processar_mensagem(
        _msg_payload(mensagem_id="D-G1", texto="gastei 150 de diesel"),
        repo,
        evo,
        g_diesel,
        now_iso="2026-12-03T15:03:00Z",
    )
    assert rg1["action"] == "asked_trip_for_expense"
    rg1_opt2 = processar_mensagem(
        _msg_payload(mensagem_id="D-G1-2", texto="2"),
        repo,
        evo,
        g_diesel,
        now_iso="2026-12-03T15:04:00Z",
    )
    assert rg1_opt2["action"] == "confirmed_auto"
    gasto1 = repo.get_record("gasto", rg1_opt2["referencia_ids"][0].split(":", 1)[1])
    assert gasto1["viagem_id"] is None
    assert "🛠️ *Gasto geral registrado!*" in evo.sent_messages[-1][1]

    # 5. Gasto operacional sem viagem -> responde com destino "Petrolina" -> abre viagem e registra nela
    rg2 = processar_mensagem(
        _msg_payload(mensagem_id="D-G2", texto="gastei 150 de diesel"),
        repo,
        evo,
        g_diesel,
        now_iso="2026-12-03T15:05:00Z",
    )
    assert rg2["action"] == "asked_trip_for_expense"
    rg2_dest = processar_mensagem(
        _msg_payload(mensagem_id="D-G2-DEST", texto="Petrolina"),
        repo,
        evo,
        g_diesel,
        now_iso="2026-12-03T15:06:00Z",
    )
    assert rg2_dest["action"] == "confirmed_auto"
    v_pet = repo.get_viagem_aberta(owner)
    assert v_pet is not None
    assert v_pet["origem"] == "Petrolina"
    gasto2 = repo.get_record("gasto", rg2_dest["referencia_ids"][0].split(":", 1)[1])
    assert gasto2["viagem_id"] == v_pet["$id"]

    # 6. Gasto com categoria geral ("pneu") MESMO COM viagem aberta -> grava viagem_id = None
    g_pneu = _make_gemini({"tipo": "gasto", "categoria": "pneu", "valor_centavos": 85000})
    rg3 = processar_mensagem(
        _msg_payload(mensagem_id="D-PNEU", texto="gastei 850 de pneu"),
        repo,
        evo,
        g_pneu,
        now_iso="2026-12-03T15:07:00Z",
    )
    assert rg3["action"] == "confirmed_auto"
    gasto3 = repo.get_record("gasto", rg3["referencia_ids"][0].split(":", 1)[1])
    assert gasto3["viagem_id"] is None
    assert "🛠️ *Gasto geral registrado!*" in evo.sent_messages[-1][1]


def test_dica_estoque_zerado_em_venda_e_perda() -> None:
    repo = InMemoryRepo()
    _seed_base(repo)
    repo.seed(
        "compra",
        "c-100",
        {
            "owner_id": "5511999999999",
            "viagem_id": "viagem-1",
            "parceiro_id": "forn-joao",
            "quantidade": 100,
            "preco_unit_centavos": 200,
            "status": CONFIRMADO,
        },
    )
    evo = FakeEvolutionClient()

    # Venda de 90 -> ainda sobram 10, sem dica
    g_v90 = _make_gemini(
        {
            "tipo": "venda",
            "itens": [{"quantidade": 90, "preco_unit_centavos": 400}],
            "parceiro_nome": "Central",
        }
    )
    r1 = processar_mensagem(
        _msg_payload(mensagem_id="Z1", texto="vendi 90 a 4 pro Central"),
        repo,
        evo,
        g_v90,
        now_iso="2026-11-30T15:00:00Z",
    )
    assert "Estoque zerado" not in r1["message"]

    # Perda de 10 -> estoque chega a 0 -> exibe dica!
    g_p10 = _make_gemini({"tipo": "perda", "itens": [{"quantidade": 10}], "motivo": "quebra"})
    r2 = processar_mensagem(
        _msg_payload(mensagem_id="Z2", texto="perdi 10"),
        repo,
        evo,
        g_p10,
        now_iso="2026-11-30T15:01:00Z",
    )
    assert "_Estoque zerado! Mande `encerrar viagem` quando quiser fechar._" in r2["message"]


# ---------------------------------------------------------------------------
# BLOCO 3 — Campo produto e unidade na viagem + detecção de produto diferente
# ---------------------------------------------------------------------------


def test_bloco3_produto_e_unidade_preenchidos_e_troca_produto_diferente() -> None:
    repo = InMemoryRepo()
    _seed_base(repo)
    owner = "5511999999999"
    evo = FakeEvolutionClient()

    # 1. Primeira compra em viagem sem produto/unidade -> atualiza viagem
    g1 = _make_gemini(
        {
            "tipo": "compra",
            "itens": [{"produto": "laranja", "quantidade": 100, "preco_unit_centavos": 200}],
            "parceiro_nome": "Seu João",
            "unidade": "cx",
        }
    )
    r1 = processar_mensagem(
        _msg_payload(mensagem_id="B3-1", texto="comprei 100 cx laranja a 2 do Seu João"),
        repo,
        evo,
        g1,
        now_iso="2026-11-30T15:00:00Z",
    )
    assert r1["action"] == "confirmed_auto"
    v1 = repo.get_record("viagem", "viagem-1")
    assert v1["produto"] == "laranja"
    assert v1["unidade"] == "cx"

    # 2. Segunda compra com produto semelhante ("Laranjas", WRatio >= 85) -> mantém mesma viagem
    g2 = _make_gemini(
        {
            "tipo": "compra",
            "itens": [{"produto": "Laranjas", "quantidade": 50, "preco_unit_centavos": 210}],
            "parceiro_nome": "Seu João",
            "unidade": "cx",
        }
    )
    r2 = processar_mensagem(
        _msg_payload(mensagem_id="B3-2", texto="comprei 50 cx laranjas a 2,10 do Seu João"),
        repo,
        evo,
        g2,
        now_iso="2026-11-30T15:05:00Z",
    )
    assert r2["action"] == "confirmed_auto"
    assert repo.get_viagem_aberta(owner)["$id"] == "viagem-1"

    # 3. Terceira compra com produto diferente ("melancia", WRatio < 85) -> pergunta troca
    g3 = _make_gemini(
        {
            "tipo": "compra",
            "itens": [{"produto": "melancia", "quantidade": 80, "preco_unit_centavos": 500}],
            "parceiro_nome": "Seu João",
            "unidade": "kg",
        }
    )
    r3 = processar_mensagem(
        _msg_payload(mensagem_id="B3-3", texto="comprei 80 kg melancia a 5 do Seu João"),
        repo,
        evo,
        g3,
        now_iso="2026-11-30T15:10:00Z",
    )
    assert r3["action"] == "asked_product_switch"
    assert "laranja" in r3["message"].lower()
    assert "melancia" in r3["message"].lower()
    raw_draft = repo.get_record("lancamento_raw", r3["lancamento_raw_id"])
    draft_payload = json.loads(raw_draft["json_llm"])
    assert draft_payload["_acao"] == "produto_diferente"
    assert draft_payload["viagem_atual_id"] == "viagem-1"
    assert draft_payload["novo_produto"] == "melancia"
    assert draft_payload["parceiro_id"] == "forn-joao"

    # 4. Confirma com "sim" -> encerra viagem-1, cria nova viagem de melancia (kg) e registra compra confirmada!
    r3_sim = processar_mensagem(
        _msg_payload(mensagem_id="B3-4", texto="sim"),
        repo,
        evo,
        g3,
        now_iso="2026-11-30T15:11:00Z",
    )
    assert r3_sim["action"] == "confirmed_auto"
    assert repo.get_record("viagem", "viagem-1")["status"] == VIAGEM_ENCERRADA
    v_nova = repo.get_viagem_aberta(owner)
    assert v_nova is not None
    assert v_nova["$id"] != "viagem-1"
    assert v_nova["produto"] == "melancia"
    assert v_nova["unidade"] == "kg"
    compra_nova = repo.get_record("compra", r3_sim["referencia_ids"][0].split(":", 1)[1])
    assert compra_nova["status"] == CONFIRMADO
    assert compra_nova["viagem_id"] == v_nova["$id"]
    assert compra_nova["parceiro_id"] == "forn-joao"
    assert compra_nova["quantidade"] == 80
    assert compra_nova["preco_unit_centavos"] == 500


# ---------------------------------------------------------------------------
# BLOCO 4 — Transferência de Sobra pelo Custo e Produto Incompatível
# ---------------------------------------------------------------------------


def test_bloco4_transferencia_sobra_pelo_custo_sem_contaminar_vendas_nem_fiado() -> None:
    repo = InMemoryRepo()
    owner = "5511999999999"
    repo.seed(
        "viagem",
        "v1",
        {
            "owner_id": owner,
            "data": "2026-11-30",
            "origem": "CEASA",
            "produto": "Laranja",
            "unidade": "cx",
            "status": VIAGEM_ABERTA,
        },
    )
    # 100 cx * R$ 2,00 = R$ 200,00
    repo.seed(
        "compra",
        "c1",
        {
            "owner_id": owner,
            "viagem_id": "v1",
            "parceiro_id": "forn-joao",
            "quantidade": 100,
            "preco_unit_centavos": 200,
            "origem": ORIGEM_LANCAMENTO_NORMAL,
            "status": CONFIRMADO,
        },
    )
    # 60 cx * R$ 3,50 = R$ 210,00 (recebido R$ 100,00 -> fiado R$ 110,00)
    repo.seed(
        "venda",
        "vd1",
        {
            "owner_id": owner,
            "viagem_id": "v1",
            "parceiro_id": "cli-central",
            "quantidade": 60,
            "preco_unit_centavos": 350,
            "valor_pago_centavos": 10000,
            "status": CONFIRMADO,
        },
    )
    # Gasto R$ 20,00
    repo.seed(
        "gasto",
        "g1",
        {
            "owner_id": owner,
            "viagem_id": "v1",
            "categoria": "diesel",
            "valor_centavos": 2000,
            "status": CONFIRMADO,
        },
    )

    evo = FakeEvolutionClient()
    fake_client = MagicMock()
    gemini = GeminiExtractor(client=fake_client, model="gemini-3.5-flash-lite")

    # 1. Pedir nova viagem Petrolina com 40 cx em estoque -> pergunta de 1 toque (1/2/3)
    r_ask = processar_mensagem(
        _msg_payload(mensagem_id="T4-ASK", texto="nova viagem Petrolina"),
        repo,
        evo,
        gemini,
        now_iso="2026-12-01T15:00:00Z",
    )
    assert r_ask["action"] == "asked_close_and_open"
    assert "40 cx" in r_ask["message"]
    assert "R$ 80,00" in r_ask["message"]
    assert "transferir para Petrolina" in r_ask["message"]

    # 2. Escolher "sim" também transfere 40 cx pelo custo (R$ 80,00 = R$ 2,00/cx);
    # testamos "1" aqui e "sim" no teste de opções abaixo.
    r_conf = processar_mensagem(
        _msg_payload(mensagem_id="T4-1", texto="1"),
        repo,
        evo,
        gemini,
        now_iso="2026-12-01T15:01:00Z",
    )
    assert r_conf["action"] == "trip_opened"
    assert "🔄 *Sobra transferida:* 40 cx pelo custo de R$ 80,00 (R$ 2,00/cx)." in r_conf["message"]
    assert repo.get_record("viagem", "v1")["status"] == VIAGEM_ENCERRADA

    v2 = repo.get_viagem_aberta(owner)
    assert v2 is not None
    assert v2["origem"] == "Petrolina"
    assert v2["produto"] == "Laranja"
    assert v2["unidade"] == "cx"

    # V1: estoque 0, vendas reais inalteradas (21000), lucro 7000 (60*(350-200) - 2000)
    compras_v1 = [_to_compra(r) for r in repo.list_lancamentos("compra", owner, viagem_id="v1", status=CONFIRMADO)]
    vendas_v1 = [_to_venda(r) for r in repo.list_lancamentos("venda", owner, viagem_id="v1", status=CONFIRMADO)]
    gastos_v1 = [_to_gasto(r) for r in repo.list_lancamentos("gasto", owner, viagem_id="v1", status=CONFIRMADO)]
    perdas_v1 = [_to_perda(r) for r in repo.list_lancamentos("perda", owner, viagem_id="v1", status=CONFIRMADO)]
    m_v1 = calcular_metricas_viagem(compras_v1, vendas_v1, gastos_v1, perdas_v1, viagem_id="v1")
    assert m_v1.resumo.estoque == 0
    assert m_v1.resumo.total_vendas_centavos == 21000
    assert m_v1.resumo.lucro_centavos == 7000
    assert m_v1.qtd_perdida == 0
    assert m_v1.qtd_transferida == 40
    assert m_v1.total_transferencias_saida_centavos == 8000

    # Fiado não foi contaminado pela transferência
    todas_vendas = [_to_venda(r) for r in repo.list_lancamentos("venda", owner, status=CONFIRMADO)]
    todos_pags = [_to_pagamento(r) for r in repo.list_lancamentos("pagamento", owner, status=CONFIRMADO)]
    assert calcular_fiado(todas_vendas, todos_pags).total_em_aberto_centavos == 11000

    # V2 recebeu compra de transferência (40 cx a R$ 2,00, parceiro_id="")
    compras_v2_rows = repo.list_lancamentos("compra", owner, viagem_id=v2["$id"], status=CONFIRMADO)
    assert len(compras_v2_rows) == 1
    assert compras_v2_rows[0]["origem"] == ORIGEM_LANCAMENTO_TRANSFERENCIA
    assert compras_v2_rows[0]["quantidade"] == 40
    assert compras_v2_rows[0]["preco_unit_centavos"] == 200
    assert compras_v2_rows[0]["parceiro_id"] == ""
    assert fake_client.models.generate_content.call_count == 0


def test_bloco4_sobra_opcoes_perda_e_manter_alerta() -> None:
    repo = InMemoryRepo()
    owner = "5511999999999"
    evo = FakeEvolutionClient()
    fake_client = MagicMock()
    gemini = GeminiExtractor(client=fake_client, model="gemini-3.5-flash-lite")

    # Cenário A: escolha "2" (lançar como perda)
    repo.seed(
        "viagem",
        "va",
        {"owner_id": owner, "data": "2026-11-30", "origem": "CEASA", "produto": "Manga", "unidade": "cx", "status": VIAGEM_ABERTA},
    )
    repo.seed(
        "compra",
        "ca",
        {"owner_id": owner, "viagem_id": "va", "parceiro_id": "f1", "quantidade": 50, "preco_unit_centavos": 300, "status": CONFIRMADO},
    )
    processar_mensagem(
        _msg_payload(mensagem_id="OPT2-ASK", texto="nova viagem Juazeiro"),
        repo,
        evo,
        gemini,
        now_iso="2026-12-01T15:00:00Z",
    )
    r2 = processar_mensagem(
        _msg_payload(mensagem_id="OPT2-ANS", texto="2"),
        repo,
        evo,
        gemini,
        now_iso="2026-12-01T15:01:00Z",
    )
    assert r2["action"] == "trip_opened"
    assert repo.get_record("viagem", "va")["status"] == VIAGEM_ENCERRADA
    perdas_va = repo.list_lancamentos("perda", owner, viagem_id="va", status=CONFIRMADO)
    assert len(perdas_va) == 1
    assert perdas_va[0]["origem"] == ORIGEM_LANCAMENTO_NORMAL
    assert perdas_va[0]["valor_centavos"] == 0
    assert perdas_va[0]["quantidade"] == 50
    vb = repo.get_viagem_aberta(owner)
    assert vb is not None
    assert vb["origem"] == "Juazeiro"
    assert vb["produto"] is None
    assert repo.list_lancamentos("compra", owner, viagem_id=vb["$id"], status=CONFIRMADO) == []

    # Cenário B: escolha "3" (encerrar mantendo alerta sem perda nem transferência)
    repo.seed(
        "compra",
        "cb",
        {"owner_id": owner, "viagem_id": vb["$id"], "parceiro_id": "f1", "quantidade": 30, "preco_unit_centavos": 400, "status": CONFIRMADO},
    )
    processar_mensagem(
        _msg_payload(mensagem_id="OPT3-ASK", texto="nova viagem Salvador"),
        repo,
        evo,
        gemini,
        now_iso="2026-12-02T15:00:00Z",
    )
    r3 = processar_mensagem(
        _msg_payload(mensagem_id="OPT3-ANS", texto="3"),
        repo,
        evo,
        gemini,
        now_iso="2026-12-02T15:01:00Z",
    )
    assert r3["action"] == "trip_opened"
    assert repo.get_record("viagem", vb["$id"])["status"] == VIAGEM_ENCERRADA
    assert repo.list_lancamentos("perda", owner, viagem_id=vb["$id"], status=CONFIRMADO) == []
    vc = repo.get_viagem_aberta(owner)
    assert vc is not None
    assert vc["origem"] == "Salvador"
    assert repo.list_lancamentos("compra", owner, viagem_id=vc["$id"], status=CONFIRMADO) == []

    # Cenário C: escolha "sim" também executa transferência de sobra pelo custo
    repo.update_record("viagem", vc["$id"], {"produto": "Uva", "unidade": "cx"})
    repo.seed(
        "compra",
        "cc",
        {"owner_id": owner, "viagem_id": vc["$id"], "parceiro_id": "f1", "quantidade": 20, "preco_unit_centavos": 500, "status": CONFIRMADO},
    )
    processar_mensagem(
        _msg_payload(mensagem_id="OPTSIM-ASK", texto="nova viagem Recife"),
        repo,
        evo,
        gemini,
        now_iso="2026-12-03T15:00:00Z",
    )
    r_sim = processar_mensagem(
        _msg_payload(mensagem_id="OPTSIM-ANS", texto="sim"),
        repo,
        evo,
        gemini,
        now_iso="2026-12-03T15:01:00Z",
    )
    assert r_sim["action"] == "trip_opened"
    assert "🔄 *Sobra transferida:* 20 cx pelo custo de R$ 100,00 (R$ 5,00/cx)." in r_sim["message"]
    vd = repo.get_viagem_aberta(owner)
    assert vd is not None
    assert vd["produto"] == "Uva"
    assert vd["unidade"] == "cx"


def test_bloco4_produto_diferente_com_sobra_nao_transfere_e_oferece_perda_ou_manter() -> None:
    repo = InMemoryRepo()
    _seed_base(repo)
    owner = "5511999999999"
    repo.update_record("viagem", "viagem-1", {"produto": "laranja", "unidade": "cx"})
    repo.seed(
        "compra",
        "c-laranja",
        {
            "owner_id": owner,
            "viagem_id": "viagem-1",
            "parceiro_id": "forn-joao",
            "quantidade": 50,
            "preco_unit_centavos": 200,
            "status": CONFIRMADO,
        },
    )
    evo = FakeEvolutionClient()
    g_mel = _make_gemini(
        {
            "tipo": "compra",
            "itens": [{"produto": "melancia", "quantidade": 80, "preco_unit_centavos": 500}],
            "parceiro_nome": "Seu João",
            "unidade": "kg",
        }
    )

    r_ask = processar_mensagem(
        _msg_payload(mensagem_id="PD-ASK", texto="comprei 80 kg melancia a 5 do Seu João"),
        repo,
        evo,
        g_mel,
        now_iso="2026-12-01T15:00:00Z",
    )
    assert r_ask["action"] == "asked_product_switch"
    assert "50 cx" in r_ask["message"]
    assert "não transferíveis" in r_ask["message"]

    # Escolhe "2" (perda) -> baixa sobra da viagem-1 como perda normal e NÃO transfere para melancia!
    r_perda = processar_mensagem(
        _msg_payload(mensagem_id="PD-2", texto="2"),
        repo,
        evo,
        g_mel,
        now_iso="2026-12-01T15:01:00Z",
    )
    assert r_perda["action"] == "confirmed_auto"
    assert repo.get_record("viagem", "viagem-1")["status"] == VIAGEM_ENCERRADA
    perdas_v1 = repo.list_lancamentos("perda", owner, viagem_id="viagem-1", status=CONFIRMADO)
    assert len(perdas_v1) == 1
    assert perdas_v1[0]["origem"] == ORIGEM_LANCAMENTO_NORMAL
    assert perdas_v1[0]["quantidade"] == 50

    v_mel = repo.get_viagem_aberta(owner)
    assert v_mel is not None
    assert v_mel["produto"] == "melancia"
    assert v_mel["unidade"] == "kg"
    compras_mel = repo.list_lancamentos("compra", owner, viagem_id=v_mel["$id"], status=CONFIRMADO)
    assert len(compras_mel) == 1
    assert compras_mel[0]["origem"] == ORIGEM_LANCAMENTO_NORMAL
    assert compras_mel[0]["quantidade"] == 80


# ---------------------------------------------------------------------------
# BLOCO 5 — Conta de Fiado por Cliente, Saldo no Pagamento e Card de Resumo
# ---------------------------------------------------------------------------


def test_bloco5_fiado_lista_extrato_pagamento_feedback_e_resumo() -> None:
    repo = InMemoryRepo()
    _seed_base(repo)
    owner = "5511999999999"
    repo.seed(
        "parceiro",
        "cli-silva",
        {
            "owner_id": owner,
            "tipo": "cliente",
            "nome": "Empório Silva",
            "nome_normalizado": "emporio silva",
            "apelidos": ["Silva"],
        },
    )
    evo = FakeEvolutionClient()
    fake_client = MagicMock()
    gemini_noop = GeminiExtractor(client=fake_client, model="gemini-3.5-flash-lite")

    # 1. Fiado zerado inicialmente
    r0 = processar_mensagem(
        _msg_payload(mensagem_id="F0", texto="fiado"),
        repo,
        evo,
        gemini_noop,
        now_iso="2026-12-01T15:00:00Z",
    )
    assert r0["action"] == "fiado_sent"
    assert "Fiado zerado" in r0["message"]

    # Seed vendas fiado:
    # Mercado Central: 100 * 300 = 30000, pago na entrega 15000 -> deve R$ 150,00
    repo.seed(
        "venda",
        "vd-central",
        {
            "owner_id": owner,
            "viagem_id": "viagem-1",
            "parceiro_id": "cli-central",
            "quantidade": 100,
            "preco_unit_centavos": 300,
            "valor_pago_centavos": 15000,
            "status": CONFIRMADO,
        },
    )
    # Empório Silva: 100 * 400 = 40000, pago 0 -> deve R$ 400,00
    repo.seed(
        "venda",
        "vd-silva",
        {
            "owner_id": owner,
            "viagem_id": "viagem-1",
            "parceiro_id": "cli-silva",
            "quantidade": 100,
            "preco_unit_centavos": 400,
            "valor_pago_centavos": 0,
            "status": CONFIRMADO,
        },
    )

    # 2. Comando "quem deve" lista ordenado do maior para o menor + total
    r_lista = processar_mensagem(
        _msg_payload(mensagem_id="F1", texto="quem deve"),
        repo,
        evo,
        gemini_noop,
        now_iso="2026-12-01T15:01:00Z",
    )
    assert r_lista["action"] == "fiado_sent"
    msg_lista = r_lista["message"]
    assert "Empório Silva" in msg_lista
    assert "R$ 400,00" in msg_lista
    assert "Mercado Central" in msg_lista
    assert "R$ 150,00" in msg_lista
    assert msg_lista.index("Empório Silva") < msg_lista.index("Mercado Central")
    assert "💳 *Total em aberto:* *R$ 550,00*" in msg_lista

    # 3. Extrato individual: "fiado Central"
    r_cli = processar_mensagem(
        _msg_payload(mensagem_id="F2", texto="fiado Central"),
        repo,
        evo,
        gemini_noop,
        now_iso="2026-12-01T15:02:00Z",
    )
    assert r_cli["action"] == "fiado_sent"
    assert "Mercado Central" in r_cli["message"]
    assert "R$ 300,00" in r_cli["message"]
    assert "R$ 150,00" in r_cli["message"]

    # 4. Cliente não encontrado
    r_404 = processar_mensagem(
        _msg_payload(mensagem_id="F3", texto="fiado Padaria Fantasma"),
        repo,
        evo,
        gemini_noop,
        now_iso="2026-12-01T15:03:00Z",
    )
    assert r_404["action"] == "fiado_sent"
    assert "Não encontrei" in r_404["message"]

    # 5. Card de resumo inclui Fiado total em aberto
    r_res = processar_mensagem(
        _msg_payload(mensagem_id="F4", texto="resumo"),
        repo,
        evo,
        gemini_noop,
        now_iso="2026-12-01T15:04:00Z",
    )
    assert r_res["action"] == "summary_sent"
    assert "💳 *Fiado total em aberto:* R$ 550,00" in r_res["message"]
    assert fake_client.models.generate_content.call_count == 0

    # 6. Pagamento parcial de R$ 50,00 do Central -> feedback de saldo restante R$ 100,00
    g_pag1 = _make_gemini({"tipo": "pagamento", "valor_centavos": 5000, "parceiro_nome": "Central"})
    r_pag1 = processar_mensagem(
        _msg_payload(mensagem_id="F5", texto="recebi 50 do Central"),
        repo,
        evo,
        g_pag1,
        now_iso="2026-12-01T15:05:00Z",
    )
    assert r_pag1["action"] == "confirmed_auto"
    assert "(_saldo restante: R$ 100,00_)" in r_pag1["message"]
    assert "\n" not in r_pag1["message"]

    # 7. Pagamento do restante R$ 100,00 -> feedback conta quitada!
    g_pag2 = _make_gemini({"tipo": "pagamento", "valor_centavos": 10000, "parceiro_nome": "Central"})
    r_pag2 = processar_mensagem(
        _msg_payload(mensagem_id="F6", texto="recebi 100 do Central"),
        repo,
        evo,
        g_pag2,
        now_iso="2026-12-01T15:06:00Z",
    )
    assert r_pag2["action"] == "confirmed_auto"
    assert "(_conta quitada!_)" in r_pag2["message"]

    # 8. Lista de fiado agora mostra apenas Empório Silva (R$ 400,00)
    r_lista2 = processar_mensagem(
        _msg_payload(mensagem_id="F7", texto="fiado"),
        repo,
        evo,
        gemini_noop,
        now_iso="2026-12-01T15:07:00Z",
    )
    assert "Mercado Central" not in r_lista2["message"]
    assert "Empório Silva" in r_lista2["message"]
    assert "R$ 400,00" in r_lista2["message"]


# ---------------------------------------------------------------------------
# BLOCO 6 — Comando `hoje` + `desfaz` por Número ou Alvo
# ---------------------------------------------------------------------------


def test_bloco6_hoje_desfaz_numero_termo_guia_e_aguardando_seguro() -> None:
    assert _extrair_alvo_desfaz("desfaz") is None
    assert _extrair_alvo_desfaz("desfaz 2") == (2, None)
    assert _extrair_alvo_desfaz("cancelar #3") == (3, None)
    assert _extrair_alvo_desfaz("desfaz o diesel") == (None, "diesel")
    assert _extrair_alvo_desfaz("cancela a compra") == (None, "compra")

    repo = InMemoryRepo()
    _seed_base(repo)
    owner = "5511999999999"
    evo = FakeEvolutionClient()
    fake_client = MagicMock()
    gemini_noop = GeminiExtractor(client=fake_client, model="gemini-3.5-flash-lite")

    # Guia inclui fiado, hoje e desfaz 2
    r_ajuda = processar_mensagem(
        _msg_payload(mensagem_id="H-AJUDA", texto="ajuda"),
        repo,
        evo,
        gemini_noop,
        now_iso="2026-11-30T20:00:00Z",
    )
    assert "`fiado`" in r_ajuda["message"]
    assert "`hoje`" in r_ajuda["message"]
    assert "`desfaz 2`" in r_ajuda["message"]

    # `hoje` vazio
    r_vazio = processar_mensagem(
        _msg_payload(mensagem_id="H-0", texto="hoje"),
        repo,
        evo,
        gemini_noop,
        now_iso="2026-11-30T20:00:00Z",
    )
    assert r_vazio["action"] == "today_list_sent"
    assert "Nenhum lançamento confirmado hoje" in r_vazio["message"]

    # Seed 4 lançamentos de hoje + 1 transferência técnica (que deve ser ignorada)
    repo.seed(
        "compra",
        "c-1",
        {
            "owner_id": owner,
            "viagem_id": "viagem-1",
            "parceiro_id": "forn-joao",
            "quantidade": 100,
            "preco_unit_centavos": 215,
            "origem": ORIGEM_LANCAMENTO_NORMAL,
            "status": CONFIRMADO,
            "$createdAt": "2026-11-30T13:00:00+00:00",
        },
    )
    repo.seed(
        "compra",
        "c-transf",
        {
            "owner_id": owner,
            "viagem_id": "viagem-1",
            "parceiro_id": "",
            "quantidade": 20,
            "preco_unit_centavos": 200,
            "origem": ORIGEM_LANCAMENTO_TRANSFERENCIA,
            "status": CONFIRMADO,
            "$createdAt": "2026-11-30T13:30:00+00:00",
        },
    )
    repo.seed(
        "gasto",
        "g-diesel-1",
        {
            "owner_id": owner,
            "viagem_id": "viagem-1",
            "categoria": "diesel",
            "valor_centavos": 18000,
            "status": CONFIRMADO,
            "$createdAt": "2026-11-30T14:00:00+00:00",
        },
    )
    repo.seed(
        "venda",
        "vd-1",
        {
            "owner_id": owner,
            "viagem_id": "viagem-1",
            "parceiro_id": "cli-central",
            "quantidade": 50,
            "preco_unit_centavos": 350,
            "valor_pago_centavos": 17500,
            "status": CONFIRMADO,
            "$createdAt": "2026-11-30T15:00:00+00:00",
        },
    )
    repo.seed(
        "gasto",
        "g-diesel-2",
        {
            "owner_id": owner,
            "viagem_id": "viagem-1",
            "categoria": "diesel",
            "valor_centavos": 25000,
            "status": CONFIRMADO,
            "$createdAt": "2026-11-30T16:00:00+00:00",
        },
    )

    # 1. Comando `hoje` lista 1..4 ignorando transferência
    r_hoje = processar_mensagem(
        _msg_payload(mensagem_id="H-1", texto="hoje"),
        repo,
        evo,
        gemini_noop,
        now_iso="2026-11-30T20:00:00Z",
    )
    assert r_hoje["action"] == "today_list_sent"
    assert "1. 🛒 Compra (João Silva): 100 un · R$ 215,00" in r_hoje["message"]
    assert "2. ⛽ Gasto (diesel): R$ 180,00" in r_hoje["message"]
    assert "3. 💰 Venda (Mercado Central): 50 un · R$ 175,00" in r_hoje["message"]
    assert "4. ⛽ Gasto (diesel): R$ 250,00" in r_hoje["message"]
    assert "5." not in r_hoje["message"]

    # 2. `desfaz 2` cancela exatamente o item #2 (g-diesel-1), mantendo os demais
    r_d2 = processar_mensagem(
        _msg_payload(mensagem_id="H-2", texto="desfaz 2"),
        repo,
        evo,
        gemini_noop,
        now_iso="2026-11-30T20:01:00Z",
    )
    assert r_d2["action"] == "cancelled_target"
    assert r_d2["doc_id"] == "g-diesel-1"
    assert "Desfeito (#2)" in r_d2["message"]
    assert repo.get_record("gasto", "g-diesel-1")["status"] == CANCELADO
    assert repo.get_record("compra", "c-1")["status"] == CONFIRMADO
    assert repo.get_record("venda", "vd-1")["status"] == CONFIRMADO
    assert repo.get_record("gasto", "g-diesel-2")["status"] == CONFIRMADO

    # 3. `desfaz 99` -> target_not_found
    r_d99 = processar_mensagem(
        _msg_payload(mensagem_id="H-3", texto="desfaz 99"),
        repo,
        evo,
        gemini_noop,
        now_iso="2026-11-30T20:02:00Z",
    )
    assert r_d99["action"] == "target_not_found"
    assert "#99" in r_d99["message"]

    # 4. `desfaz o diesel` -> cancela o gasto de diesel mais recente (g-diesel-2)
    r_diesel = processar_mensagem(
        _msg_payload(mensagem_id="H-4", texto="desfaz o diesel"),
        repo,
        evo,
        gemini_noop,
        now_iso="2026-11-30T20:03:00Z",
    )
    assert r_diesel["action"] == "cancelled_target"
    assert r_diesel["doc_id"] == "g-diesel-2"
    assert repo.get_record("gasto", "g-diesel-2")["status"] == CANCELADO

    # 5. Termo inexistente -> target_not_found
    r_none = processar_mensagem(
        _msg_payload(mensagem_id="H-5", texto="desfaz pedagio"),
        repo,
        evo,
        gemini_noop,
        now_iso="2026-11-30T20:04:00Z",
    )
    assert r_none["action"] == "target_not_found"
    assert "pedagio" in r_none["message"]
    assert fake_client.models.generate_content.call_count == 0

    # 6. Durante ESTADO_AGUARDANDO (rascunho de parceiro), `fiado` e `hoje` não cancelam nem viram nome de parceiro
    g_sem_parceiro = _make_gemini(
        {"tipo": "compra", "itens": [{"quantidade": 50, "preco_unit_centavos": 200}], "parceiro_nome": None}
    )
    r_pend = processar_mensagem(
        _msg_payload(mensagem_id="H-PEND", texto="comprei 50 a 2"),
        repo,
        evo,
        g_sem_parceiro,
        now_iso="2026-11-30T20:05:00Z",
    )
    assert r_pend["action"] == "asked_partner"
    assert repo.get_conversa(owner)["estado"] == ESTADO_AGUARDANDO

    r_fiado_ag = processar_mensagem(
        _msg_payload(mensagem_id="H-FIADO-AG", texto="fiado"),
        repo,
        evo,
        gemini_noop,
        now_iso="2026-11-30T20:06:00Z",
    )
    assert r_fiado_ag["action"] == "fiado_sent"
    assert repo.get_conversa(owner)["estado"] == ESTADO_AGUARDANDO

    r_hoje_ag = processar_mensagem(
        _msg_payload(mensagem_id="H-HOJE-AG", texto="hoje"),
        repo,
        evo,
        gemini_noop,
        now_iso="2026-11-30T20:07:00Z",
    )
    assert r_hoje_ag["action"] == "today_list_sent"
    assert repo.get_conversa(owner)["estado"] == ESTADO_AGUARDANDO

    # `desfaz 1` durante ESTADO_AGUARDANDO cancela o item #1 de hoje mantendo o rascunho pendente
    r_desfaz_ag = processar_mensagem(
        _msg_payload(mensagem_id="H-DESF-AG", texto="desfaz 1"),
        repo,
        evo,
        gemini_noop,
        now_iso="2026-11-30T20:08:00Z",
    )
    assert r_desfaz_ag["action"] == "cancelled_target"
    assert r_desfaz_ag["doc_id"] == "c-1"
    assert repo.get_record("compra", "c-1")["status"] == CANCELADO
    assert repo.get_conversa(owner)["estado"] == ESTADO_AGUARDANDO


def test_venda_sem_preco_pergunta_valores_e_confirma_em_seguida() -> None:
    repo = InMemoryRepo()
    evo = FakeEvolutionClient()
    owner = "5511999999999"
    repo.seed(
        "viagem",
        "viagem-1",
        {
            "owner_id": owner,
            "data": "2026-12-13",
            "origem": "CEASA",
            "produto": "abacaxi",
            "unidade": "un",
            "status": VIAGEM_ABERTA,
        },
    )
    repo.seed(
        "parceiro",
        "cli-ze",
        {
            "owner_id": owner,
            "tipo": "cliente",
            "nome": "ze da manga",
            "nome_normalizado": "ze da manga",
            "apelidos": [],
        },
    )
    repo.seed(
        "compra",
        "c-1",
        {
            "owner_id": owner,
            "viagem_id": "viagem-1",
            "parceiro_id": "forn-1",
            "quantidade": 500,
            "preco_unit_centavos": 200,
            "status": CONFIRMADO,
            "$createdAt": "2026-12-13T08:00:00+00:00",
        },
    )

    gemini = _make_gemini(
        {
            "tipo": "venda",
            "itens": [
                {
                    "produto": "abacaxi",
                    "quantidade": 300,
                    "preco_unit_centavos": None,
                    "valor_centavos": None,
                }
            ],
            "parceiro_nome": "ze da manga",
        }
    )

    r1 = processar_mensagem(
        _msg_payload(
            mensagem_id="V-INCOMP-1",
            texto="vendi 300 abacaxis pro ze da manga",
        ),
        repo,
        evo,
        gemini,
        now_iso="2026-12-13T10:00:00Z",
    )
    assert r1["action"] == "asked_values"
    assert "preço" in r1["question"].lower()
    assert "300 abacaxi" in r1["question"]
    assert repo.get_conversa(owner)["estado"] == ESTADO_AGUARDANDO

    r2 = processar_mensagem(
        _msg_payload(mensagem_id="V-INCOMP-2", texto="3,50"),
        repo,
        evo,
        gemini,
        now_iso="2026-12-13T10:01:00Z",
    )
    assert r2["action"] == "confirmed_auto"
    assert "300" in r2["message"]
    assert "R$ 3,50" in r2["message"]
    assert "R$ 1.050,00" in r2["message"]

    vendas = list(repo.tables["venda"].values())
    assert len(vendas) == 1
    assert vendas[0]["quantidade"] == 300
    assert vendas[0]["preco_unit_centavos"] == 350
    assert vendas[0]["status"] == CONFIRMADO

