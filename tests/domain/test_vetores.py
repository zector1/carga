"""Testes parametrizados a partir dos vetores JSON compartilhados Python/Dart."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from domain.entidades import Compra, Gasto, Pagamento, Parceiro, Perda, Venda
from domain.estoque import calcular_estoque
from domain.fiado import calcular_fiado
from domain.matching import encontrar_parceiro, normalizar_nome
from domain.radar import simular_radar
from domain.transferencia import calcular_transferencia_sobra
from domain.viagem import resumir_viagem

VECTORS_DIR = Path(__file__).resolve().parents[2] / "shared" / "test_vectors"


def _carregar_vetores(nome_arquivo: str) -> dict[str, Any]:
    caminho = VECTORS_DIR / nome_arquivo
    return json.loads(caminho.read_text(encoding="utf-8"))


def _assert_sem_floats(obj: Any, trilha: str = "raiz") -> None:
    if isinstance(obj, float):
        raise AssertionError(f"Float proibido encontrado em {trilha}: {obj!r}")
    if isinstance(obj, dict):
        for chave, valor in obj.items():
            _assert_sem_floats(valor, f"{trilha}.{chave}")
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            _assert_sem_floats(item, f"{trilha}[{idx}]")


@pytest.mark.parametrize(
    "arquivo",
    [
        "radar.json",
        "estoque.json",
        "viagem.json",
        "matching.json",
        "transferencia.json",
        "fiado.json",
    ],
)
def test_vetores_json_nao_contem_floats(arquivo: str) -> None:
    dados = _carregar_vetores(arquivo)
    assert isinstance(dados["descricao"], str)
    assert isinstance(dados["casos"], list) and dados["casos"]
    _assert_sem_floats(dados, arquivo)


RADAR_CASOS = _carregar_vetores("radar.json")["casos"]


@pytest.mark.parametrize("caso", RADAR_CASOS, ids=[c["nome"] for c in RADAR_CASOS])
def test_radar_vetores(caso: dict[str, Any]) -> None:
    ent = caso["entrada"]
    esp = caso["esperado"]

    res = simular_radar(
        qtd=ent["qtd"],
        preco_compra_centavos=ent["preco_compra_centavos"],
        preco_venda_centavos=ent["preco_venda_centavos"],
        custo_rota_centavos=ent["custo_rota_centavos"],
        perda_bps=ent["perda_bps"],
        perda_min_bps=ent["perda_min_bps"],
        perda_max_bps=ent["perda_max_bps"],
    )

    assert type(res.investimento_centavos) is int
    assert type(res.capital_necessario_centavos) is int
    assert res.investimento_centavos == esp["investimento_centavos"]
    assert res.capital_necessario_centavos == esp["capital_necessario_centavos"]
    assert set(res.cenarios.keys()) == set(esp["cenarios"].keys())

    for chave, c_esp in esp["cenarios"].items():
        c_obt = res.cenarios[chave]
        assert type(c_obt.perda_bps) is int
        assert type(c_obt.vendaveis) is int
        assert type(c_obt.venda_estimada_centavos) is int
        assert type(c_obt.lucro_liquido_centavos) is int
        assert type(c_obt.preco_empate_centavos) is int
        assert c_obt.perda_bps == c_esp["perda_bps"]
        assert c_obt.vendaveis == c_esp["vendaveis"]
        assert c_obt.venda_estimada_centavos == c_esp["venda_estimada_centavos"]
        assert c_obt.lucro_liquido_centavos == c_esp["lucro_liquido_centavos"]
        assert c_obt.preco_empate_centavos == c_esp["preco_empate_centavos"]


ESTOQUE_CASOS = _carregar_vetores("estoque.json")["casos"]


@pytest.mark.parametrize("caso", ESTOQUE_CASOS, ids=[c["nome"] for c in ESTOQUE_CASOS])
def test_estoque_vetores(caso: dict[str, Any]) -> None:
    ent = caso["entrada"]
    compras = [Compra(**c) for c in ent["compras"]]
    vendas = [Venda(**v) for v in ent["vendas"]]
    perdas = [Perda(**p) for p in ent["perdas"]]

    saldo = calcular_estoque(
        compras=compras,
        vendas=vendas,
        perdas=perdas,
        viagem_id=ent["viagem_id"],
    )
    assert type(saldo) is int
    assert saldo == caso["esperado"]["estoque"]


VIAGEM_CASOS = _carregar_vetores("viagem.json")["casos"]


@pytest.mark.parametrize("caso", VIAGEM_CASOS, ids=[c["nome"] for c in VIAGEM_CASOS])
def test_viagem_vetores(caso: dict[str, Any]) -> None:
    ent = caso["entrada"]
    esp = caso["esperado"]

    compras = [Compra(**c) for c in ent["compras"]]
    vendas = [Venda(**v) for v in ent["vendas"]]
    gastos = [Gasto(**g) for g in ent["gastos"]]
    perdas = [Perda(**p) for p in ent["perdas"]]

    resumo = resumir_viagem(
        compras=compras,
        vendas=vendas,
        gastos=gastos,
        perdas=perdas,
        viagem_id=ent["viagem_id"],
    )

    assert type(resumo.total_compras_centavos) is int
    assert type(resumo.total_vendas_centavos) is int
    assert type(resumo.total_gastos_centavos) is int
    assert type(resumo.lucro_centavos) is int
    assert type(resumo.estoque) is int
    assert resumo.total_compras_centavos == esp["total_compras_centavos"]
    assert resumo.total_vendas_centavos == esp["total_vendas_centavos"]
    assert resumo.total_gastos_centavos == esp["total_gastos_centavos"]
    assert resumo.lucro_centavos == esp["lucro_centavos"]
    assert resumo.estoque == esp["estoque"]


MATCHING_CASOS = _carregar_vetores("matching.json")["casos"]


@pytest.mark.parametrize("caso", MATCHING_CASOS, ids=[c["nome"] for c in MATCHING_CASOS])
def test_matching_vetores(caso: dict[str, Any]) -> None:
    ent = caso["entrada"]
    esp = caso["esperado"]

    assert normalizar_nome(ent["nome"]) == esp["nome_normalizado"]

    parceiros = [Parceiro(**p) for p in ent["parceiros"]]
    res = encontrar_parceiro(
        nome=ent["nome"],
        parceiros=parceiros,
        tipo=ent["tipo"],
        limiar=ent["limiar"],
    )

    assert type(res.score) is int
    assert res.ambiguo is esp["ambiguo"]
    assert res.score == esp["score"]
    if esp["parceiro_id"] is None:
        assert res.parceiro is None
    else:
        assert res.parceiro is not None
        assert res.parceiro.id == esp["parceiro_id"]


TRANSFERENCIA_CASOS = _carregar_vetores("transferencia.json")["casos"]


@pytest.mark.parametrize(
    "caso", TRANSFERENCIA_CASOS, ids=[c["nome"] for c in TRANSFERENCIA_CASOS]
)
def test_transferencia_vetores(caso: dict[str, Any]) -> None:
    ent = caso["entrada"]
    esp = caso["esperado"]

    compras = [Compra(**c) for c in ent["compras"]]
    vendas = [Venda(**v) for v in ent["vendas"]]
    perdas = [Perda(**p) for p in ent["perdas"]]

    res = calcular_transferencia_sobra(
        compras=compras,
        vendas=vendas,
        perdas=perdas,
        viagem_id=ent["viagem_id"],
        produto_origem=ent["produto_origem"],
        produto_destino=ent["produto_destino"],
    )

    assert type(res.qtd_sobra) is int
    assert type(res.custo_medio_unit_centavos) is int
    assert type(res.custo_sobra_centavos) is int
    assert type(res.produtos_compativeis) is bool
    assert res.qtd_sobra == esp["qtd_sobra"]
    assert res.custo_medio_unit_centavos == esp["custo_medio_unit_centavos"]
    assert res.custo_sobra_centavos == esp["custo_sobra_centavos"]
    assert res.produtos_compativeis is esp["produtos_compativeis"]


FIADO_CASOS = _carregar_vetores("fiado.json")["casos"]


@pytest.mark.parametrize("caso", FIADO_CASOS, ids=[c["nome"] for c in FIADO_CASOS])
def test_fiado_vetores(caso: dict[str, Any]) -> None:
    ent = caso["entrada"]
    esp = caso["esperado"]

    vendas = [Venda(**v) for v in ent["vendas"]]
    pagamentos = [Pagamento(**p) for p in ent["pagamentos"]]

    res = calcular_fiado(
        vendas=vendas,
        pagamentos=pagamentos,
        parceiro_id=ent["parceiro_id"],
    )

    assert type(res.total_em_aberto_centavos) is int
    assert res.total_em_aberto_centavos == esp["total_em_aberto_centavos"]
    assert list(res.por_cliente.keys()) == sorted(esp["por_cliente"].keys())

    for pid, c_esp in esp["por_cliente"].items():
        c_obt = res.por_cliente[pid]
        assert c_obt.parceiro_id == c_esp["parceiro_id"]
        assert type(c_obt.total_vendido_centavos) is int
        assert type(c_obt.total_pago_na_venda_centavos) is int
        assert type(c_obt.total_pagamentos_centavos) is int
        assert type(c_obt.saldo_devedor_centavos) is int
        assert type(c_obt.credito_centavos) is int
        assert c_obt.total_vendido_centavos == c_esp["total_vendido_centavos"]
        assert c_obt.total_pago_na_venda_centavos == c_esp["total_pago_na_venda_centavos"]
        assert c_obt.total_pagamentos_centavos == c_esp["total_pagamentos_centavos"]
        assert c_obt.saldo_devedor_centavos == c_esp["saldo_devedor_centavos"]
        assert c_obt.credito_centavos == c_esp["credito_centavos"]
