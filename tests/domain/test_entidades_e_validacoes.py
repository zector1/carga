"""Testes unitários de entidades, validações estritas e casos de borda do domínio."""

from __future__ import annotations

from dataclasses import FrozenInstanceError

import pytest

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
