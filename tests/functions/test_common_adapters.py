"""Testes unitários dos adaptadores em functions/common/ (sem rede)."""

from __future__ import annotations

import base64
import json
from types import SimpleNamespace
from unittest.mock import MagicMock

import httpx
import pytest
from appwrite.enums.execution_method import ExecutionMethod
from appwrite.exception import AppwriteException

from functions.common.appwrite_repo import AppwriteRepo
from functions.common.evolution_client import EvolutionClient, EvolutionError
from functions.common.gemini_extractor import (
    ExtractionValidationError,
    GeminiExtractor,
    validar_json_extracao,
)
from functions.common.ids import build_appwrite_id, is_valid_appwrite_id, normalizar_telefone
from functions.common.money import formatar_centavos_brl


def test_build_appwrite_id_preserva_valido_e_hasheia_invalido() -> None:
    curto = "BAE5941234567890"
    assert is_valid_appwrite_id(curto)
    assert build_appwrite_id(curto) == curto

    longo = "MSG_" + "A" * 50
    hashed_longo = build_appwrite_id(longo)
    assert len(hashed_longo) == 36
    assert is_valid_appwrite_id(hashed_longo)
    assert hashed_longo == build_appwrite_id(longo)  # determinístico

    com_simbolo_inicio = "_id_invalido"
    assert not is_valid_appwrite_id(com_simbolo_inicio)
    hashed_simbolo = build_appwrite_id(com_simbolo_inicio)
    assert len(hashed_simbolo) == 36
    assert is_valid_appwrite_id(hashed_simbolo)

    com_caractere_invalido = "wa:msg/123@lid"
    hashed_char = build_appwrite_id(com_caractere_invalido)
    assert len(hashed_char) == 36
    assert is_valid_appwrite_id(hashed_char)


def test_normalizar_telefone() -> None:
    assert normalizar_telefone("5511999998888@s.whatsapp.net") == "5511999998888"
    assert normalizar_telefone("5511999998888:12@s.whatsapp.net") == "5511999998888"
    assert normalizar_telefone("+55 (11) 99999-8888") == "5511999998888"


def test_formatar_centavos_brl() -> None:
    assert formatar_centavos_brl(645000) == "R$ 6.450,00"
    assert formatar_centavos_brl(215) == "R$ 2,15"
    assert formatar_centavos_brl(0) == "R$ 0,00"
    assert formatar_centavos_brl(-150) == "-R$ 1,50"
    with pytest.raises(TypeError):
        formatar_centavos_brl(2.15)  # type: ignore[arg-type]


def test_appwrite_repo_create_mensagem_conflito_409_e_trigger_async() -> None:
    tables_db = MagicMock()
    functions = MagicMock()
    repo = AppwriteRepo(database_id="carga", tables_db=tables_db, functions=functions)

    tables_db.create_row.return_value = SimpleNamespace(
        id="msg1", data={"owner_id": "5511999999999", "recebida_em": "2026-11-30T00:00:00Z"}
    )
    created, doc = repo.create_mensagem("msg1", "5511999999999", "2026-11-30T00:00:00Z")
    assert created is True
    assert doc is not None and doc["$id"] == "msg1"

    tables_db.create_row.side_effect = AppwriteException("Duplicate", code=409, type="row_already_exists")
    created_dup, doc_dup = repo.create_mensagem("msg1", "5511999999999", "2026-11-30T00:00:00Z")
    assert created_dup is False
    assert doc_dup is None

    repo.trigger_processar("processar", {"owner_id": "5511999999999"})
    functions.create_execution.assert_called_once()
    kwargs = functions.create_execution.call_args.kwargs
    assert kwargs["function_id"] == "processar"
    assert kwargs["xasync"] is True
    assert kwargs["method"] == ExecutionMethod.POST


def test_evolution_client_send_text_e_download_media_mock_transport() -> None:
    requests_log: list[tuple[str, dict]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        requests_log.append((str(request.url), body))
        if request.url.path.endswith("/message/sendText/carga"):
            return httpx.Response(201, json={"key": {"id": "sent-1"}})
        if request.url.path.endswith("/chat/getBase64FromMediaMessage/carga"):
            b64 = base64.b64encode(b"audio-bin").decode("ascii")
            return httpx.Response(
                200,
                json={"base64": f"data:audio/ogg;base64,{b64}", "mimetype": "audio/ogg"},
            )
        return httpx.Response(404)

    http_client = httpx.Client(transport=httpx.MockTransport(handler))
    evo = EvolutionClient(
        base_url="https://evo.exemplo.local",
        api_key="secret",
        instance="carga",
        http_client=http_client,
    )

    resp = evo.send_text("5511999999999", "Olá!")
    assert resp["key"]["id"] == "sent-1"

    media = evo.get_base64_from_media_message("MSG-99", remote_jid="5511999999999@s.whatsapp.net")
    assert media.data == b"audio-bin"
    assert media.mime_type == "audio/ogg"
    assert len(requests_log) == 2


def test_evolution_client_erro_http() -> None:
    http_client = httpx.Client(
        transport=httpx.MockTransport(lambda req: httpx.Response(500, text="fail"))
    )
    evo = EvolutionClient("https://evo.exemplo.local", "secret", "carga", http_client=http_client)
    with pytest.raises(EvolutionError):
        evo.send_text("5511999999999", "Olá!")


@pytest.mark.parametrize(
    "payload_invalido",
    [
        {"tipo": "compra", "itens": [{"quantidade": 10.5, "preco_unit_centavos": 215}]},
        {"tipo": "compra", "itens": [{"quantidade": 10.0, "preco_unit_centavos": 215}]},
        {"tipo": "venda", "itens": [{"quantidade": 10, "preco_unit_centavos": 3.25}]},
        {"tipo": "venda", "itens": [{"quantidade": True, "preco_unit_centavos": 325}]},
        {"tipo": "gasto", "categoria": "diesel", "valor_centavos": 150.0},
        {"tipo": "compra", "itens": [{"quantidade": 0, "preco_unit_centavos": 200}]},
    ],
)
def test_validar_json_extracao_rejeita_float_e_tipos_invalidos(payload_invalido: dict) -> None:
    with pytest.raises(ExtractionValidationError):
        validar_json_extracao(json.dumps(payload_invalido))


def test_gemini_extractor_texto_e_audio_mock() -> None:
    fake_client = MagicMock()
    fake_client.models.generate_content.return_value = SimpleNamespace(
        text=json.dumps(
            {
                "tipo": "compra",
                "itens": [{"produto": "laranja", "quantidade": 3000, "preco_unit_centavos": 215}],
                "parceiro_nome": "João Silva",
            }
        )
    )

    extractor = GeminiExtractor(client=fake_client, model="gemini-2.5-flash")
    res_texto = extractor.extract_from_text("Comprei 3000 laranjas a 2,15 do João Silva")
    assert res_texto.tipo == "compra"
    assert res_texto.itens[0].quantidade == 3000
    assert res_texto.itens[0].preco_unit_centavos == 215

    res_audio = extractor.extract_from_audio(b"ogg-bytes", "audio/ogg")
    assert res_audio.tipo == "compra"
    assert fake_client.models.generate_content.call_count == 2
