"""Simulador determinístico do Radar de Preço e Margem."""

from __future__ import annotations

from dataclasses import dataclass

from domain.aritmetica import div_arred


@dataclass(frozen=True)
class CenarioRadar:
    """Resultado de um cenário de perda no Radar."""

    perda_bps: int
    vendaveis: int
    venda_estimada_centavos: int
    lucro_liquido_centavos: int
    preco_empate_centavos: int


@dataclass(frozen=True)
class ResultadoRadar:
    """Resultado completo da simulação do Radar."""

    investimento_centavos: int
    capital_necessario_centavos: int
    cenarios: dict[str, CenarioRadar]


def _validar_int(valor: object, nome: str) -> int:
    if type(valor) is not int:
        raise TypeError(f"{nome} deve ser int (recebido {type(valor).__name__})")
    return valor


def _validar_bps(valor: object, nome: str) -> int:
    v = _validar_int(valor, nome)
    if v < 0 or v > 10000:
        raise ValueError(f"{nome} deve estar entre 0 e 10000 (recebido {v})")
    return v


def _calcular_cenario(
    qtd: int,
    preco_venda_centavos: int,
    custo_rota_centavos: int,
    capital_necessario_centavos: int,
    perda_bps: int,
) -> CenarioRadar:
    vendaveis = div_arred(qtd * (10000 - perda_bps), 10000)
    venda_estimada = vendaveis * preco_venda_centavos
    lucro_liquido = venda_estimada - capital_necessario_centavos
    preco_empate = div_arred(venda_estimada - custo_rota_centavos, qtd)
    return CenarioRadar(
        perda_bps=perda_bps,
        vendaveis=vendaveis,
        venda_estimada_centavos=venda_estimada,
        lucro_liquido_centavos=lucro_liquido,
        preco_empate_centavos=preco_empate,
    )


def simular_radar(
    qtd: int,
    preco_compra_centavos: int,
    preco_venda_centavos: int,
    custo_rota_centavos: int,
    perda_bps: int,
    perda_min_bps: int | None = None,
    perda_max_bps: int | None = None,
) -> ResultadoRadar:
    """Simula investimento, capital necessário e cenários do Radar em centavos."""
    qtd_v = _validar_int(qtd, "qtd")
    if qtd_v <= 0:
        raise ValueError(f"qtd deve ser > 0 (recebido {qtd_v})")

    compra_v = _validar_int(preco_compra_centavos, "preco_compra_centavos")
    venda_v = _validar_int(preco_venda_centavos, "preco_venda_centavos")
    rota_v = _validar_int(custo_rota_centavos, "custo_rota_centavos")
    perda_esp = _validar_bps(perda_bps, "perda_bps")

    investimento = qtd_v * compra_v
    capital_necessario = investimento + rota_v

    cenarios: dict[str, CenarioRadar] = {}
    if perda_min_bps is not None:
        min_v = _validar_bps(perda_min_bps, "perda_min_bps")
        cenarios["min"] = _calcular_cenario(
            qtd_v, venda_v, rota_v, capital_necessario, min_v
        )

    cenarios["esperada"] = _calcular_cenario(
        qtd_v, venda_v, rota_v, capital_necessario, perda_esp
    )

    if perda_max_bps is not None:
        max_v = _validar_bps(perda_max_bps, "perda_max_bps")
        cenarios["max"] = _calcular_cenario(
            qtd_v, venda_v, rota_v, capital_necessario, max_v
        )

    return ResultadoRadar(
        investimento_centavos=investimento,
        capital_necessario_centavos=capital_necessario,
        cenarios=cenarios,
    )
