"""Testes unitários dos adaptadores em functions/common/ (sem rede)."""

from __future__ import annotations

import base64
import json
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import httpx
import pytest
from appwrite.enums.execution_method import ExecutionMethod
from appwrite.exception import AppwriteException

from functions.common.appwrite_repo import AppwriteRepo
from functions.common.evolution_client import EvolutionClient, EvolutionError
from functions.common.gemini_extractor import (
    TIPOS_COMANDO,
    TIPOS_EXTRATO,
    TIPOS_LANCAMENTO,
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
        {"tipo": "consulta", "valor_centavos": 10.5},
        {"tipo": "abrir_viagem", "valor_pago_centavos": True},
        {"tipo": "abrir_viagem", "itens": [{"quantidade": 1.5}]},
        {"tipo": "abrir_viagem", "origem": 123},
        {"tipo": "compra", "itens": [{"quantidade": 10, "preco_unit_centavos": 200}], "unidade": True},
    ],
)
def test_validar_json_extracao_rejeita_float_e_tipos_invalidos(payload_invalido: dict) -> None:
    with pytest.raises(ExtractionValidationError):
        validar_json_extracao(json.dumps(payload_invalido))


def test_validar_json_extracao_comandos_e_unidade() -> None:
    assert TIPOS_EXTRATO == TIPOS_LANCAMENTO | TIPOS_COMANDO

    abrir = validar_json_extracao(
        json.dumps({"tipo": "abrir_viagem", "origem": "Petrolina", "unidade": "cx"})
    )
    assert abrir.tipo == "abrir_viagem"
    assert abrir.origem == "Petrolina"
    assert abrir.unidade == "cx"
    assert abrir.itens == ()

    for tipo_cmd in (
        "encerrar_viagem",
        "reabrir_viagem",
        "confirmar",
        "cancelar",
        "consulta",
        "ajuda",
        "desconhecido",
    ):
        res = validar_json_extracao({"tipo": tipo_cmd, "transcricao": "fala"})
        assert res.tipo == tipo_cmd
        assert res.itens == ()
        assert res.transcricao == "fala"

    compra_un = validar_json_extracao(
        {
            "tipo": "compra",
            "itens": [{"produto": "manga", "quantidade": 500, "preco_unit_centavos": 215}],
            "unidade": "cx",
        }
    )
    assert compra_un.unidade == "cx"
    assert compra_un.itens[0].quantidade == 500


def test_gemini_extractor_comandos_mock() -> None:
    fake_client = MagicMock()
    fake_client.models.generate_content.side_effect = [
        SimpleNamespace(
            text=json.dumps({"tipo": "abrir_viagem", "origem": "Petrolina", "unidade": "cx"})
        ),
        SimpleNamespace(
            text=json.dumps({"tipo": "confirmar", "transcricao": "pode lançar"})
        ),
        SimpleNamespace(text=json.dumps({"tipo": "desconhecido"})),
    ]

    extractor = GeminiExtractor(client=fake_client, model="gemini-2.5-flash")

    r1 = extractor.extract_from_text("comecei viagem pra Petrolina de caixa")
    assert r1.tipo == "abrir_viagem"
    assert r1.origem == "Petrolina"
    assert r1.unidade == "cx"

    r2 = extractor.extract_from_audio(b"ogg-sim", "audio/ogg")
    assert r2.tipo == "confirmar"
    assert r2.transcricao == "pode lançar"

    r3 = extractor.extract_from_text("valeu obrigado")
    assert r3.tipo == "desconhecido"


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


def _run_with_blocked_imports(blocked_prefixes: tuple[str, ...], statement: str) -> None:
    """Executa um import isolado em subprocesso bloqueando módulos via sys.meta_path."""
    repo_root = Path(__file__).resolve().parents[2]
    script = (
        "import sys\n"
        f"BLOCKED = {blocked_prefixes!r}\n"
        "class _Blocker:\n"
        "    def find_spec(self, fullname, path=None, target=None):\n"
        "        if any(fullname == b or fullname.startswith(b + '.') for b in BLOCKED):\n"
        "            raise ModuleNotFoundError(f'Bloqueado no teste: {fullname}')\n"
        "        return None\n"
        "sys.meta_path.insert(0, _Blocker())\n"
        f"{statement}\n"
    )
    subprocess.run(
        [sys.executable, "-c", script],
        cwd=str(repo_root),
        check=True,
        capture_output=True,
        text=True,
    )


def test_functions_common_lazy_imports_nao_carregam_deps_pesadas() -> None:
    # Nota: appwrite>=28.0.0 depende transitivamente de pydantic (appwrite.models.base_model),
    # portanto bloqueamos httpx/google e os módulos internos pesados (evolution_client/gemini_extractor).
    _run_with_blocked_imports(
        ("httpx", "google", "functions.common.evolution_client", "functions.common.gemini_extractor"),
        "import functions.webhook.entrypoint as ep; assert callable(ep.main)",
    )
    _run_with_blocked_imports(
        ("google", "functions.common.gemini_extractor"),
        "import functions.resumo_noturno.entrypoint as ep; assert callable(ep.main)",
    )

    from functions.common import (
        AppwriteRepo as LazyAppwriteRepo,
        EvolutionClient as LazyEvolutionClient,
        GeminiExtractor as LazyGeminiExtractor,
        build_appwrite_id as lazy_build_appwrite_id,
        formatar_centavos_brl as lazy_formatar_centavos_brl,
    )

    assert LazyAppwriteRepo is AppwriteRepo
    assert LazyEvolutionClient is EvolutionClient
    assert LazyGeminiExtractor is GeminiExtractor
    assert lazy_build_appwrite_id is build_appwrite_id
    assert lazy_formatar_centavos_brl is formatar_centavos_brl

    with pytest.raises(AttributeError):
        getattr(__import__("functions.common", fromlist=["__name__"]), "SimboloInexistente")


def test_parse_brl_para_centavos_e_extracao_incompleta() -> None:
    from functions.common.money import parse_brl_para_centavos

    assert parse_brl_para_centavos("3,50") == 350
    assert parse_brl_para_centavos("R$ 1.050,00") == 105000
    assert parse_brl_para_centavos("2") == 200
    assert parse_brl_para_centavos("3.5") == 350
    assert parse_brl_para_centavos("sem valor") is None

    incompleta = validar_json_extracao(
        json.dumps(
            {
                "tipo": "venda",
                "itens": [{"produto": "abacaxi", "quantidade": 300, "preco_unit_centavos": None}],
                "parceiro_nome": "ze da manga",
            }
        ),
        allow_incomplete=True,
    )
    assert incompleta.tipo == "venda"
    assert incompleta.parceiro_nome == "ze da manga"
    assert incompleta.itens[0].quantidade == 300
    assert incompleta.itens[0].preco_unit_centavos is None
