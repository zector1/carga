"""Núcleo de domínio puro do sistema Carga."""

from domain.aritmetica import div_arred
from domain.entidades import (
    CANCELADO,
    CONFIRMADO,
    ORIGEM_LANCAMENTO_NORMAL,
    ORIGEM_LANCAMENTO_TRANSFERENCIA,
    ORIGEM_MANUAL,
    ORIGEM_PIX,
    ORIGENS_LANCAMENTO,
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
from domain.fiado import ResumoFiadoCliente, ResumoFiadoGeral, calcular_fiado
from domain.matching import ResultadoMatch, encontrar_parceiro, normalizar_nome
from domain.radar import CenarioRadar, ResultadoRadar, simular_radar
from domain.transferencia import (
    ResultadoTransferencia,
    calcular_transferencia_sobra,
    produtos_sao_compativeis,
)
from domain.viagem import (
    MetricasViagem,
    ResumoViagem,
    calcular_metricas_viagem,
    resumir_viagem,
)

__all__ = [
    "CANCELADO",
    "CONFIRMADO",
    "ORIGEM_LANCAMENTO_NORMAL",
    "ORIGEM_LANCAMENTO_TRANSFERENCIA",
    "ORIGEM_MANUAL",
    "ORIGEM_PIX",
    "ORIGENS_LANCAMENTO",
    "PENDENTE",
    "TIPO_CLIENTE",
    "TIPO_FORNECEDOR",
    "VIAGEM_ABERTA",
    "VIAGEM_ENCERRADA",
    "CenarioRadar",
    "Compra",
    "Gasto",
    "MetricasViagem",
    "Pagamento",
    "Parametros",
    "Parceiro",
    "Perda",
    "Produto",
    "ResultadoMatch",
    "ResultadoRadar",
    "ResultadoTransferencia",
    "ResumoFiadoCliente",
    "ResumoFiadoGeral",
    "ResumoViagem",
    "Venda",
    "Viagem",
    "calcular_estoque",
    "calcular_fiado",
    "calcular_metricas_viagem",
    "calcular_transferencia_sobra",
    "div_arred",
    "encontrar_parceiro",
    "normalizar_nome",
    "produtos_sao_compativeis",
    "resumir_viagem",
    "simular_radar",
]
