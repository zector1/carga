"""Núcleo de domínio puro do sistema Carga."""

from domain.aritmetica import div_arred
from domain.entidades import (
    CANCELADO,
    CONFIRMADO,
    ORIGEM_MANUAL,
    ORIGEM_PIX,
    PENDENTE,
    TIPO_CLIENTE,
    TIPO_FORNECEDOR,
    VIAGEM_ABERTA,
    VIAGEM_ENCERRADA,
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
from domain.estoque import calcular_estoque
from domain.matching import ResultadoMatch, encontrar_parceiro, normalizar_nome
from domain.radar import CenarioRadar, ResultadoRadar, simular_radar
from domain.viagem import ResumoViagem, resumir_viagem

__all__ = [
    "CANCELADO",
    "CONFIRMADO",
    "ORIGEM_MANUAL",
    "ORIGEM_PIX",
    "PENDENTE",
    "TIPO_CLIENTE",
    "TIPO_FORNECEDOR",
    "VIAGEM_ABERTA",
    "VIAGEM_ENCERRADA",
    "CenarioRadar",
    "Compra",
    "Gasto",
    "Pagamento",
    "Parametros",
    "Parceiro",
    "Perda",
    "Produto",
    "ResultadoMatch",
    "ResultadoRadar",
    "ResumoViagem",
    "Venda",
    "Viagem",
    "calcular_estoque",
    "div_arred",
    "encontrar_parceiro",
    "normalizar_nome",
    "resumir_viagem",
    "simular_radar",
]
