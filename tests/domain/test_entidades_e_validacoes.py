"""Testes unitários de entidades, validações estritas e casos de borda do domínio."""

from __future__ import annotations

from dataclasses import FrozenInstanceError

import pytest

from domain import (
    ORIGEM_LANCAMENTO_NORMAL,
    ORIGEM_LANCAMENTO_TRANSFERENCIA,
    ORIGENS_LANCAMENTO,
    MetricasViagem,
    ResultadoTransferencia,
    ResumoFiadoCliente,
    ResumoFiadoGeral,
    calcular_fiado,
    calcular_metricas_viagem,
    calcular_transferencia_sobra,
    produtos_sao_compativeis,
    resumir_viagem,
)
from domain.aritmetica import div_arred
from domain.entidades import (
    CANCELADO,
    CONFIRMADO,
    PENDENTE,
    Compra,
    Gasto,
    Pagamento,
    Parametros,
    Parceiro,
    Perda,
    Produto,
    Venda,
    Viagem,
)
from domain.matching import encontrar_parceiro, normalizar_nome
from domain.radar import simular_radar


def test_constantes_status() -> None:
    assert PENDENTE == "pendente"
    assert CONFIRMADO == "confirmado"
    assert CANCELADO == "cancelado"


def test_entidades_frozen_e_owner_id() -> None:
    viagem = Viagem(owner_id="o1", data="2026-11-30", origem="CEASA")
    parceiro = Parceiro(
        owner_id="o1",
        tipo="cliente",
        nome="José",
        apelidos=["Zé"],
        lat=-23.5,
        lng=-46.6,
    )
    compra = Compra("o1", "v1", "p1", 10, 200)
    gasto = Gasto("o1", "v1", "frete", 5000)
    venda = Venda("o1", "v1", "p1", 5, 300)
    pagamento = Pagamento("o1", "vd1", 1500, "2026-11-30")
    perda = Perda("o1", "v1", 2)
    parametros = Parametros("o1", 325, 138000, 200, 700)
    produto = Produto("o1", "Tomate", "cx")

    for ent in (viagem, parceiro, compra, gasto, venda, pagamento, perda, parametros, produto):
        assert ent.owner_id == "o1"

    assert parceiro.apelidos == ("Zé",)
    assert compra.status == PENDENTE
    assert gasto.status == PENDENTE
    assert venda.status == PENDENTE
    assert perda.status == PENDENTE

    with pytest.raises(FrozenInstanceError):
        compra.quantidade = 20  # type: ignore[misc]


@pytest.mark.parametrize("valor_invalido", [10.0, 10.5, True, False, "10", None])
def test_rejeita_float_e_bool_em_entidades(valor_invalido: object) -> None:
    with pytest.raises(TypeError):
        Compra("o1", "v1", "p1", valor_invalido, 200)  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        Compra("o1", "v1", "p1", 10, valor_invalido)  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        Gasto("o1", "v1", "frete", valor_invalido)  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        Venda("o1", "v1", "p1", valor_invalido, 300)  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        Venda("o1", "v1", "p1", 10, valor_invalido)  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        Venda("o1", "v1", "p1", 10, 300, valor_pago_centavos=valor_invalido)  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        Pagamento("o1", "vd1", valor_invalido, "2026-11-30")  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        Perda("o1", "v1", valor_invalido)  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        Parametros("o1", valor_invalido, 1000, 100, 500)  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        Parametros("o1", 300, valor_invalido, 100, 500)  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        Parametros("o1", 300, 1000, valor_invalido, 500)  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        Parametros("o1", 300, 1000, 100, valor_invalido)  # type: ignore[arg-type]


def test_rejeita_quantidades_negativas_e_valores_invalidos() -> None:
    with pytest.raises(ValueError):
        Compra("o1", "v1", "p1", -1, 200)
    with pytest.raises(ValueError):
        Venda("o1", "v1", "p1", -1, 300)
    with pytest.raises(ValueError):
        Perda("o1", "v1", -1)
    with pytest.raises(ValueError):
        Compra("o1", "v1", "p1", 10, 200, status="invalido")
    with pytest.raises(ValueError):
        Viagem("o1", "2026-11-30", "CEASA", status="pausada")
    with pytest.raises(ValueError):
        Parceiro("o1", "motorista", "Carlos")
    with pytest.raises(TypeError):
        Parceiro("o1", "cliente", "Carlos", apelidos="Carlinhos")  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        Pagamento("o1", "vd1", 100, "2026-11-30", origem="boleto")
    with pytest.raises(ValueError):
        Parametros("o1", 300, 1000, 0, 10001)


def test_div_arred_deterministico_e_validacoes() -> None:
    assert div_arred(5, 2) == 3
    assert div_arred(3, 2) == 2
    assert div_arred(1, 2) == 1
    assert div_arred(0, 2) == 0
    assert div_arred(-1, 2) == 0
    assert div_arred(-3, 2) == -1
    assert div_arred(-18, 10) == -2
    assert div_arred(-15, 10) == -1

    with pytest.raises(ValueError):
        div_arred(10, 0)
    with pytest.raises(ValueError):
        div_arred(10, -2)
    with pytest.raises(TypeError):
        div_arred(10.0, 2)  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        div_arred(True, 2)  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        div_arred(10, True)  # type: ignore[arg-type]


def test_radar_validacoes() -> None:
    with pytest.raises(ValueError):
        simular_radar(0, 215, 325, 138000, 400)
    with pytest.raises(ValueError):
        simular_radar(-5, 215, 325, 138000, 400)
    with pytest.raises(TypeError):
        simular_radar(100.0, 215, 325, 138000, 400)  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        simular_radar(True, 215, 325, 138000, 400)  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        simular_radar(100, 215.0, 325, 138000, 400)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        simular_radar(100, 215, 325, 138000, 10001)
    with pytest.raises(ValueError):
        simular_radar(100, 215, 325, 138000, 400, perda_min_bps=-1)


def test_matching_bordas() -> None:
    assert normalizar_nome("   Açaí   &   Cia., Ltda! ") == "acai cia ltda"
    assert normalizar_nome("...") == ""

    vazio = encontrar_parceiro("   ", [])
    assert vazio.parceiro is None and vazio.score == 0 and vazio.ambiguo is False

    sem_lista = encontrar_parceiro("João", [])
    assert sem_lista.parceiro is None and sem_lista.score == 0 and sem_lista.ambiguo is False

    sem_norm = Parceiro(id="p1", owner_id="o1", tipo="cliente", nome="Açougue Bom Boi")
    res = encontrar_parceiro("acougue bom boi", [sem_norm])
    assert res.parceiro == sem_norm
    assert res.score == 100
    assert res.ambiguo is False

    # Diferença exatamente de 5 pontos (>= 5) NÃO é ambíguo
    c1 = Parceiro(id="c1", owner_id="o1", tipo="cliente", nome="Carlos Alberto")
    c2 = Parceiro(id="c2", owner_id="o1", tipo="cliente", nome="Carlos Alberto Junior")
    res_dif = encontrar_parceiro("Carlos Alberto", [c1, c2], limiar=85)
    assert res_dif.parceiro == c1
    assert res_dif.score == 100
    assert res_dif.candidatos[1][1] == 90
    assert res_dif.ambiguo is False

    with pytest.raises(TypeError):
        encontrar_parceiro("Carlos", [c1], limiar=85.0)  # type: ignore[arg-type]


def test_viagem_produto_unidade_e_pagamento_parceiro_status() -> None:
    v_default = Viagem("o1", "2026-11-30", "CEASA")
    assert v_default.produto is None
    assert v_default.unidade is None

    v_full = Viagem(
        owner_id="o1",
        data="2026-11-30",
        origem="Petrolina",
        id="v1",
        produto="Manga",
        unidade="cx",
    )
    assert v_full.produto == "Manga"
    assert v_full.unidade == "cx"

    p_default = Pagamento("o1", "vd1", 1500, "2026-11-30")
    assert p_default.parceiro_id is None
    assert p_default.status == PENDENTE

    p_full = Pagamento(
        "o1",
        "vd1",
        1500,
        "2026-11-30",
        id="pg1",
        parceiro_id="parc1",
        status=CONFIRMADO,
    )
    assert p_full.parceiro_id == "parc1"
    assert p_full.status == CONFIRMADO

    with pytest.raises(ValueError):
        Pagamento("o1", "vd1", 1500, "2026-11-30", status="estornado")


def test_calcular_metricas_viagem_casos_completos() -> None:
    compras = [
        Compra("o1", "v1", "f1", 3000, 215, status=CONFIRMADO),
        Compra("o1", "v1", "f1", 500, 200, status=PENDENTE),
        Compra("o1", "v2", "f1", 999, 200, status=CONFIRMADO),
    ]
    gastos = [
        Gasto("o1", "v1", "frete", 138000, status=CONFIRMADO),
        Gasto("o1", "v1", "diesel", 50000, status=CANCELADO),
    ]
    vendas = [
        Venda(
            "o1",
            "v1",
            "c1",
            1200,
            325,
            valor_pago_centavos=310000,
            status=CONFIRMADO,
        ),
        Venda("o1", "v1", "c2", 100, 325, valor_pago_centavos=32500, status=PENDENTE),
    ]
    perdas = [
        Perda("o1", "v1", 120, motivo="avaria", status=CONFIRMADO),
        Perda("o1", "v1", 50, motivo="descarte", status=CANCELADO),
    ]

    m = calcular_metricas_viagem(compras, vendas, gastos, perdas, viagem_id="v1")
    assert isinstance(m, MetricasViagem)
    assert m.qtd_comprada == 3000
    assert m.qtd_vendida == 1200
    assert m.qtd_perdida == 120
    assert m.resumo.estoque == 1680
    assert m.total_recebido_vendas_centavos == 310000
    assert m.total_fiado_vendas_centavos == 80000
    assert m.custo_medio_unit_centavos == 215
    assert m.valor_estoque_custo_centavos == 361200
    assert m.resumo.lucro_centavos == -393000
    assert m.preco_empate_restante_centavos == 234

    for valor in (
        m.qtd_comprada,
        m.qtd_vendida,
        m.qtd_perdida,
        m.total_recebido_vendas_centavos,
        m.total_fiado_vendas_centavos,
        m.custo_medio_unit_centavos,
        m.valor_estoque_custo_centavos,
        m.preco_empate_restante_centavos,
    ):
        assert type(valor) is int

    with pytest.raises(FrozenInstanceError):
        m.qtd_comprada = 0  # type: ignore[misc]

    # Lucro >= 0 com estoque > 0 -> preco_empate_restante_centavos == 0
    m_lucro = calcular_metricas_viagem(
        compras=[Compra("o1", "v1", "f1", 100, 200, status=CONFIRMADO)],
        vendas=[Venda("o1", "v1", "c1", 60, 400, valor_pago_centavos=25000, status=CONFIRMADO)],
        gastos=[Gasto("o1", "v1", "pedagio", 4000, status=CONFIRMADO)],
        perdas=[],
        viagem_id="v1",
    )
    assert m_lucro.resumo.estoque == 40
    assert m_lucro.resumo.lucro_centavos == 0
    assert m_lucro.total_fiado_vendas_centavos == 0
    assert m_lucro.preco_empate_restante_centavos == 0

    # Estoque == 0 -> preco_empate_restante_centavos is None e valor_estoque_custo == 0
    m_zerado = calcular_metricas_viagem(
        compras=[Compra("o1", "v1", "f1", 100, 200, status=CONFIRMADO)],
        vendas=[Venda("o1", "v1", "c1", 100, 150, status=CONFIRMADO)],
        gastos=[],
        perdas=[],
        viagem_id="v1",
    )
    assert m_zerado.resumo.estoque == 0
    assert m_zerado.valor_estoque_custo_centavos == 0
    assert m_zerado.preco_empate_restante_centavos is None

    # Sem compras -> custo_medio == 0 e preco_empate_restante is None
    m_vazio = calcular_metricas_viagem([], [], [], [], viagem_id="v1")
    assert m_vazio.custo_medio_unit_centavos == 0
    assert m_vazio.valor_estoque_custo_centavos == 0
    assert m_vazio.preco_empate_restante_centavos is None


def test_validacoes_origem_compra_perda_e_valor_centavos() -> None:
    assert ORIGEM_LANCAMENTO_NORMAL == "normal"
    assert ORIGEM_LANCAMENTO_TRANSFERENCIA == "transferencia"
    assert ORIGENS_LANCAMENTO == frozenset({"normal", "transferencia"})

    c_padrao = Compra("o1", "v1", "f1", 10, 200)
    assert c_padrao.origem == ORIGEM_LANCAMENTO_NORMAL

    c_transf = Compra(
        "o1", "v2", "f1", 10, 200, origem=ORIGEM_LANCAMENTO_TRANSFERENCIA
    )
    assert c_transf.origem == ORIGEM_LANCAMENTO_TRANSFERENCIA

    p_padrao = Perda("o1", "v1", 5)
    assert p_padrao.origem == ORIGEM_LANCAMENTO_NORMAL
    assert p_padrao.valor_centavos == 0

    p_transf = Perda(
        "o1",
        "v1",
        10,
        motivo="sobra para v2",
        status=CONFIRMADO,
        origem=ORIGEM_LANCAMENTO_TRANSFERENCIA,
        valor_centavos=2000,
    )
    assert p_transf.origem == ORIGEM_LANCAMENTO_TRANSFERENCIA
    assert p_transf.valor_centavos == 2000

    with pytest.raises(ValueError):
        Compra("o1", "v1", "f1", 10, 200, origem="bonificacao")
    with pytest.raises(ValueError):
        Perda("o1", "v1", 5, origem="ajuste")
    with pytest.raises(ValueError):
        Perda("o1", "v1", 5, valor_centavos=-1)

    for valor_invalido in (10.0, True, False, "10", None):
        with pytest.raises(TypeError):
            Perda("o1", "v1", 5, valor_centavos=valor_invalido)  # type: ignore[arg-type]


def test_credito_transferencia_em_resumir_e_metricas_viagem() -> None:
    # Viagem 1: compra 1000 @ 200 = 200.000; gasto 20.000;
    # venda 700 @ 300 = 210.000; perda normal 50; sobra = 250 @ 200 = 50.000.
    compras_v1 = [Compra("o1", "v1", "f1", 1000, 200, status=CONFIRMADO)]
    vendas_v1 = [Venda("o1", "v1", "c1", 700, 300, status=CONFIRMADO)]
    gastos_v1 = [Gasto("o1", "v1", "frete", 20000, status=CONFIRMADO)]
    perdas_v1 = [Perda("o1", "v1", 50, motivo="avaria", status=CONFIRMADO)]

    transf = calcular_transferencia_sobra(
        compras_v1,
        vendas_v1,
        perdas_v1,
        viagem_id="v1",
        produto_origem="Manga",
        produto_destino="Manga",
    )
    assert isinstance(transf, ResultadoTransferencia)
    assert transf.qtd_sobra == 250
    assert transf.custo_medio_unit_centavos == 200
    assert transf.custo_sobra_centavos == 50000
    assert transf.produtos_compativeis is True
    assert produtos_sao_compativeis("Manga", "Banana") is False

    # Lançamento de saída na v1 (Perda transferência) + entrada na v2 (Compra transferência)
    saida_v1 = Perda(
        "o1",
        "v1",
        transf.qtd_sobra,
        motivo="transferencia para v2",
        status=CONFIRMADO,
        origem=ORIGEM_LANCAMENTO_TRANSFERENCIA,
        valor_centavos=transf.custo_sobra_centavos,
    )
    saida_pendente = Perda(
        "o1",
        "v1",
        10,
        motivo="pendente",
        status=PENDENTE,
        origem=ORIGEM_LANCAMENTO_TRANSFERENCIA,
        valor_centavos=2000,
    )
    entrada_v2 = Compra(
        "o1",
        "v2",
        "transferencia",
        transf.qtd_sobra,
        transf.custo_medio_unit_centavos,
        status=CONFIRMADO,
        origem=ORIGEM_LANCAMENTO_TRANSFERENCIA,
    )
    vendas_v2 = [Venda("o1", "v2", "c2", 250, 320, status=CONFIRMADO)]

    todas_compras = [*compras_v1, entrada_v2]
    todas_vendas = [*vendas_v1, *vendas_v2]
    todas_perdas = [*perdas_v1, saida_v1, saida_pendente]

    # Na Viagem 1: vendas continuam 210.000 (sem distorção), estoque zera,
    # e lucro = 210.000 - 200.000 - 20.000 + 50.000 = +40.000
    # (exatamente: receita 210.000 - custo dos 750 vendidos/perdidos 150.000 - frete 20.000).
    resumo_v1 = resumir_viagem(
        todas_compras, todas_vendas, gastos_v1, todas_perdas, viagem_id="v1"
    )
    assert resumo_v1.total_vendas_centavos == 210000
    assert resumo_v1.total_compras_centavos == 200000
    assert resumo_v1.total_gastos_centavos == 20000
    assert resumo_v1.estoque == 0
    assert resumo_v1.lucro_centavos == 40000

    metricas_v1 = calcular_metricas_viagem(
        todas_compras, todas_vendas, gastos_v1, todas_perdas, viagem_id="v1"
    )
    assert metricas_v1.qtd_perdida == 50
    assert metricas_v1.qtd_transferida == 250
    assert metricas_v1.total_transferencias_saida_centavos == 50000
    assert metricas_v1.resumo == resumo_v1

    # Na Viagem 2: venda 250 @ 320 = 80.000, custo transferido 50.000 -> lucro = +30.000.
    resumo_v2 = resumir_viagem(
        todas_compras, todas_vendas, gastos_v1, todas_perdas, viagem_id="v2"
    )
    assert resumo_v2.total_compras_centavos == 50000
    assert resumo_v2.total_vendas_centavos == 80000
    assert resumo_v2.estoque == 0
    assert resumo_v2.lucro_centavos == 30000

    # Consolidado (v1 + v2): lucro total = 40.000 + 30.000 = 70.000
    # (= 290.000 vendas - 200.000 compra real - 20.000 frete; transferência se anula!).
    resumo_geral = resumir_viagem(
        todas_compras, todas_vendas, gastos_v1, todas_perdas, viagem_id=None
    )
    assert resumo_geral.lucro_centavos == 70000
    assert resumo_geral.estoque == 0


def test_fiado_tipos_e_congelamento() -> None:
    res = calcular_fiado(
        vendas=[Venda("o1", "v1", "c1", 10, 100, valor_pago_centavos=400, status=CONFIRMADO)],
        pagamentos=[
            Pagamento(
                "o1", "vd1", 200, "2026-12-05", parceiro_id="c1", status=CONFIRMADO
            )
        ],
    )
    assert isinstance(res, ResumoFiadoGeral)
    assert isinstance(res.por_cliente["c1"], ResumoFiadoCliente)
    assert res.total_em_aberto_centavos == 400
    with pytest.raises(FrozenInstanceError):
        res.total_em_aberto_centavos = 0  # type: ignore[misc]
