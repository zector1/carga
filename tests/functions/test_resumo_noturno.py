"""Testes unitários do resumo_noturno, appwrite.json e empacotamento."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from domain.entidades import (
    CANCELADO,
    CONFIRMADO,
    ORIGEM_LANCAMENTO_NORMAL,
    ORIGEM_LANCAMENTO_TRANSFERENCIA,
    PENDENTE,
)
from domain.viagem import ResumoViagem
from functions.resumo_noturno.summary import (
    formatar_resumo_noturno,
    gerar_e_enviar_resumos,
    listar_lancamentos_do_dia,
)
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
    assert msg.startswith("Resumo da viagem (CEASA):")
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
    assert evo.sent_messages[0][1].startswith("Resumo do dia:")


def test_formatar_resumo_noturno_titulo_viagem_vs_dia() -> None:
    resumo = ResumoViagem(
        total_compras_centavos=10000,
        total_vendas_centavos=25000,
        total_gastos_centavos=5000,
        lucro_centavos=10000,
        estoque=0,
    )
    assert formatar_resumo_noturno(resumo, origem="Petrolina").startswith(
        "Resumo da viagem (Petrolina):"
    )
    assert formatar_resumo_noturno(resumo, origem=None).startswith("Resumo do dia:")
    assert "Lançamentos de hoje" not in formatar_resumo_noturno(resumo, origem="Petrolina")


def test_resumo_noturno_inclui_lista_numerada_do_dia_e_ignora_transferencias() -> None:
    repo = InMemoryRepo()
    owner = "5511999999999"
    repo.seed(
        "viagem",
        "v-1",
        {"owner_id": owner, "data": "2026-11-30", "origem": "CEASA", "status": "aberta"},
    )
    repo.seed(
        "parceiro",
        "forn-1",
        {
            "owner_id": owner,
            "tipo": "fornecedor",
            "nome": "João Silva",
            "nome_normalizado": "joao silva",
            "apelidos": ["Seu João"],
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
            "apelidos": ["Central"],
        },
    )
    # 1. Compra manual do dia
    repo.seed(
        "compra",
        "c-manual",
        {
            "owner_id": owner,
            "viagem_id": "v-1",
            "parceiro_id": "forn-1",
            "quantidade": 100,
            "preco_unit_centavos": 215,
            "origem": ORIGEM_LANCAMENTO_NORMAL,
            "status": CONFIRMADO,
            "$createdAt": "2026-11-30T13:00:00+00:00",
        },
    )
    # Compra técnica de transferência -> entra no cálculo de estoque/compras, mas NÃO na lista manual do dia!
    repo.seed(
        "compra",
        "c-transf",
        {
            "owner_id": owner,
            "viagem_id": "v-1",
            "parceiro_id": "",
            "quantidade": 20,
            "preco_unit_centavos": 200,
            "origem": ORIGEM_LANCAMENTO_TRANSFERENCIA,
            "status": CONFIRMADO,
            "$createdAt": "2026-11-30T13:05:00+00:00",
        },
    )
    # 2. Gasto do dia
    repo.seed(
        "gasto",
        "g-diesel",
        {
            "owner_id": owner,
            "viagem_id": "v-1",
            "categoria": "diesel",
            "valor_centavos": 18000,
            "status": CONFIRMADO,
            "$createdAt": "2026-11-30T14:00:00+00:00",
        },
    )
    # 3. Venda do dia
    repo.seed(
        "venda",
        "vd-1",
        {
            "owner_id": owner,
            "viagem_id": "v-1",
            "parceiro_id": "cli-1",
            "quantidade": 50,
            "preco_unit_centavos": 350,
            "valor_pago_centavos": 10000,
            "status": CONFIRMADO,
            "$createdAt": "2026-11-30T15:00:00+00:00",
        },
    )
    # 4. Perda manual do dia
    repo.seed(
        "perda",
        "p-quebra",
        {
            "owner_id": owner,
            "viagem_id": "v-1",
            "quantidade": 10,
            "motivo": "quebra",
            "origem": ORIGEM_LANCAMENTO_NORMAL,
            "valor_centavos": 0,
            "status": CONFIRMADO,
            "$createdAt": "2026-11-30T16:00:00+00:00",
        },
    )
    # Perda técnica de transferência -> ignorada da lista manual, mas soma no crédito de lucro!
    repo.seed(
        "perda",
        "p-transf",
        {
            "owner_id": owner,
            "viagem_id": "v-1",
            "quantidade": 10,
            "motivo": "Transferência para Petrolina",
            "origem": ORIGEM_LANCAMENTO_TRANSFERENCIA,
            "valor_centavos": 2150,
            "status": CONFIRMADO,
            "$createdAt": "2026-11-30T16:30:00+00:00",
        },
    )
    # 5. Pagamento do dia
    repo.seed(
        "pagamento",
        "pag-1",
        {
            "owner_id": owner,
            "venda_id": "",
            "parceiro_id": "cli-1",
            "valor_centavos": 5000,
            "data": "2026-11-30",
            "origem": "manual",
            "status": CONFIRMADO,
            "$createdAt": "2026-11-30T17:00:00+00:00",
        },
    )
    # Registro de ontem em BRT -> ignorado na lista do dia
    repo.seed(
        "gasto",
        "g-ontem",
        {
            "owner_id": owner,
            "viagem_id": "v-1",
            "categoria": "pedagio",
            "valor_centavos": 3000,
            "status": CONFIRMADO,
            "$createdAt": "2026-11-30T01:00:00+00:00",
        },
    )

    agora = datetime(2026, 11, 30, 23, 0, tzinfo=timezone.utc)
    itens = listar_lancamentos_do_dia(repo, owner, now_utc=agora)
    assert len(itens) == 5
    assert [i.indice for i in itens] == [1, 2, 3, 4, 5]
    assert [i.doc_id for i in itens] == [
        "c-manual",
        "g-diesel",
        "vd-1",
        "p-quebra",
        "pag-1",
    ]
    assert "Compra" in itens[0].resumo_linha and "João Silva" in itens[0].resumo_linha
    assert "Gasto (diesel)" in itens[1].resumo_linha and "R$ 180,00" in itens[1].resumo_linha
    assert "Venda (Mercado Central)" in itens[2].resumo_linha and "R$ 175,00" in itens[2].resumo_linha
    assert "Perda (quebra)" in itens[3].resumo_linha and "10 un" in itens[3].resumo_linha
    assert "Pagamento (Mercado Central)" in itens[4].resumo_linha and "R$ 50,00" in itens[4].resumo_linha

    evo = FakeEvolutionClient()
    resultados = gerar_e_enviar_resumos(repo, evo, now_utc=agora)
    assert len(resultados) == 1
    msg = evo.sent_messages[0][1]
    assert msg.startswith("Resumo da viagem (CEASA):")
    assert "📋 *Lançamentos de hoje* (_mande_ `desfaz N` _para cancelar_):" in msg
    assert "1. 🛒 Compra" in msg
    assert "2. ⛽ Gasto (diesel): R$ 180,00" in msg
    assert "3. 💰 Venda (Mercado Central): 50 un · R$ 175,00" in msg
    assert "4. 📉 Perda (quebra): 10 un" in msg
    assert "5. 💵 Pagamento (Mercado Central): R$ 50,00" in msg
    assert "Transferência" not in msg
    assert "pedagio" not in msg


def test_resumo_noturno_respeita_whitelist_quando_configurada() -> None:
    repo = InMemoryRepo()
    repo.seed(
        "viagem",
        "v-ok",
        {"owner_id": "557799365672", "data": "2026-12-05", "origem": "CEASA", "status": "aberta"},
    )
    repo.seed(
        "viagem",
        "v-fora",
        {"owner_id": "5511000000000", "data": "2026-12-05", "origem": "Outro", "status": "aberta"},
    )
    evo = FakeEvolutionClient()
    resultados = gerar_e_enviar_resumos(
        repo,
        evo,
        allowed_numbers_csv="557799365672",
        now_utc=datetime(2026, 12, 5, 23, 0, tzinfo=timezone.utc),
    )
    assert [r["owner_id"] for r in resultados] == ["557799365672"]
    assert [dest for dest, _ in evo.sent_messages] == ["557799365672"]

