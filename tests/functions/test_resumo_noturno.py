"""Testes unitários do resumo_noturno, appwrite.json e empacotamento."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from domain.entidades import CANCELADO, CONFIRMADO, PENDENTE
from functions.resumo_noturno.summary import gerar_e_enviar_resumos
from scripts.empacotar_functions import empacotar_todas
from tests.functions.fakes import FakeEvolutionClient, InMemoryRepo


def test_resumo_noturno_calcula_apenas_confirmados_e_envia_ao_dono() -> None:
    repo = InMemoryRepo()
    owner = "5511999999999"
    repo.seed(
        "viagem",
        "viagem-1",
        {"owner_id": owner, "data": "2026-11-30", "origem": "CEASA", "status": "aberta"},
    )
    # 3000 * 215 = 645000 (R$ 6.450,00)
    repo.seed(
        "compra",
        "c1",
        {
            "owner_id": owner,
            "viagem_id": "viagem-1",
            "parceiro_id": "p1",
            "quantidade": 3000,
            "preco_unit_centavos": 215,
            "status": CONFIRMADO,
        },
    )
    # Pendente e cancelado devem ser ignorados!
    repo.seed(
        "compra",
        "c2",
        {
            "owner_id": owner,
            "viagem_id": "viagem-1",
            "parceiro_id": "p1",
            "quantidade": 500,
            "preco_unit_centavos": 200,
            "status": PENDENTE,
        },
    )
    # 2880 * 325 = 936000 (R$ 9.360,00)
    repo.seed(
        "venda",
        "v1",
        {
            "owner_id": owner,
            "viagem_id": "viagem-1",
            "parceiro_id": "p2",
            "quantidade": 2880,
            "preco_unit_centavos": 325,
            "status": CONFIRMADO,
        },
    )
    repo.seed(
        "venda",
        "v2",
        {
            "owner_id": owner,
            "viagem_id": "viagem-1",
            "parceiro_id": "p2",
            "quantidade": 100,
            "preco_unit_centavos": 300,
            "status": CANCELADO,
        },
    )
    # Gasto: 138000 (R$ 1.380,00)
    repo.seed(
        "gasto",
        "g1",
        {
            "owner_id": owner,
            "viagem_id": "viagem-1",
            "categoria": "frete",
            "valor_centavos": 138000,
            "status": CONFIRMADO,
        },
    )
    # Perda: 120 -> estoque = 3000 - 2880 - 120 = 0
    repo.seed(
        "perda",
        "p1",
        {
            "owner_id": owner,
            "viagem_id": "viagem-1",
            "quantidade": 120,
            "motivo": "quebra",
            "status": CONFIRMADO,
        },
    )

    evo = FakeEvolutionClient()
    resultados = gerar_e_enviar_resumos(
        repo,
        evo,
        now_utc=datetime(2026, 11, 30, 23, 0, tzinfo=timezone.utc),
    )

    assert len(resultados) == 1
    resumo = resultados[0]["resumo"]
    assert resumo.total_compras_centavos == 645000
    assert resumo.total_vendas_centavos == 936000
    assert resumo.total_gastos_centavos == 138000
    assert resumo.lucro_centavos == 153000
    assert resumo.estoque == 0

    assert len(evo.sent_messages) == 1
    dest, msg = evo.sent_messages[0]
    assert dest == owner
    assert "R$ 9.360,00" in msg
    assert "R$ 6.450,00" in msg
    assert "R$ 1.380,00" in msg
    assert "R$ 1.530,00" in msg
    assert "Estoque 0 un." in msg


def test_appwrite_json_e_empacotamento(tmp_path: Path) -> None:
    repo_root = Path(__file__).resolve().parents[2]
    appwrite_cfg = json.loads((repo_root / "appwrite.json").read_text(encoding="utf-8"))

    funcs = {f["$id"]: f for f in appwrite_cfg["functions"]}
    assert set(funcs.keys()) == {"webhook", "processar", "resumo_noturno"}
    for fn in funcs.values():
        assert fn["runtime"] == "python-3.12"
    assert funcs["resumo_noturno"]["schedule"] == "0 23 * * *"

    saidas = empacotar_todas(repo_root, build_root=tmp_path)
    assert len(saidas) == 3
    for nome in ("webhook", "processar", "resumo_noturno"):
        pkg = tmp_path / nome
        assert (pkg / "domain" / "entidades.py").is_file()
        assert (pkg / "functions" / "common" / "appwrite_repo.py").is_file()
        assert (pkg / funcs[nome]["entrypoint"]).is_file()
        assert (pkg / "requirements.txt").is_file()


def test_resumo_noturno_fallback_sem_viagem_aberta_usa_lancamentos_do_dia() -> None:
    repo = InMemoryRepo()
    owner = "5511988887777"
    repo.seed(
        "compra",
        "c-dia",
        {
            "owner_id": owner,
            "viagem_id": "",
            "parceiro_id": "p1",
            "quantidade": 100,
            "preco_unit_centavos": 300,
            "status": CONFIRMADO,
            "$createdAt": "2026-11-30T15:00:00+00:00",
        },
    )
    repo.seed(
        "venda",
        "v-dia",
        {
            "owner_id": owner,
            "viagem_id": "",
            "parceiro_id": "p2",
            "quantidade": 80,
            "preco_unit_centavos": 500,
            "status": CONFIRMADO,
            "$createdAt": "2026-11-30T18:00:00+00:00",
        },
    )
    # Dia anterior em BRT (2026-11-29 22:00 BRT = 2026-11-30 01:00 UTC) -> ignorado!
    repo.seed(
        "gasto",
        "g-ontem",
        {
            "owner_id": owner,
            "viagem_id": "",
            "categoria": "pedagio",
            "valor_centavos": 5000,
            "status": CONFIRMADO,
            "$createdAt": "2026-11-30T01:00:00+00:00",
        },
    )

    evo = FakeEvolutionClient()
    resultados = gerar_e_enviar_resumos(
        repo,
        evo,
        allowed_numbers_csv=owner,
        now_utc=datetime(2026, 11, 30, 23, 0, tzinfo=timezone.utc),
    )

    assert len(resultados) == 1
    resumo = resultados[0]["resumo"]
    assert resumo.total_compras_centavos == 30000
    assert resumo.total_vendas_centavos == 40000
    assert resumo.total_gastos_centavos == 0
    assert resumo.lucro_centavos == 10000
    assert resumo.estoque == 20
    assert len(evo.sent_messages) == 1

