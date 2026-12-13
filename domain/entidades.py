"""Entidades imutáveis de domínio do sistema Carga."""

from __future__ import annotations

from dataclasses import dataclass

PENDENTE = "pendente"
CONFIRMADO = "confirmado"
CANCELADO = "cancelado"
STATUS_LANCAMENTO = frozenset({PENDENTE, CONFIRMADO, CANCELADO})

VIAGEM_ABERTA = "aberta"
VIAGEM_ENCERRADA = "encerrada"
STATUS_VIAGEM = frozenset({VIAGEM_ABERTA, VIAGEM_ENCERRADA})

TIPO_CLIENTE = "cliente"
TIPO_FORNECEDOR = "fornecedor"
TIPOS_PARCEIRO = frozenset({TIPO_CLIENTE, TIPO_FORNECEDOR})

ORIGEM_MANUAL = "manual"
ORIGEM_PIX = "pix"
ORIGENS_PAGAMENTO = frozenset({ORIGEM_MANUAL, ORIGEM_PIX})

ORIGEM_LANCAMENTO_NORMAL = "normal"
ORIGEM_LANCAMENTO_TRANSFERENCIA = "transferencia"
ORIGENS_LANCAMENTO = frozenset(
    {ORIGEM_LANCAMENTO_NORMAL, ORIGEM_LANCAMENTO_TRANSFERENCIA}
)


def _validar_int_estrito(valor: object, nome: str) -> int:
    if type(valor) is not int:
        raise TypeError(f"{nome} deve ser int (recebido {type(valor).__name__})")
    return valor


def _validar_nao_negativo(valor: object, nome: str) -> int:
    v = _validar_int_estrito(valor, nome)
    if v < 0:
        raise ValueError(f"{nome} deve ser >= 0 (recebido {v})")
    return v


def _validar_bps(valor: object, nome: str) -> int:
    v = _validar_nao_negativo(valor, nome)
    if v > 10000:
        raise ValueError(f"{nome} deve estar entre 0 e 10000 (recebido {v})")
    return v


def _validar_opcao(valor: str, opcoes: frozenset[str], nome: str) -> None:
    if valor not in opcoes:
        permitidos = ", ".join(sorted(opcoes))
        raise ValueError(f"{nome} inválido: {valor!r} (permitidos: {permitidos})")


@dataclass(frozen=True)
class Viagem:
    """Representa uma viagem de carga."""

    owner_id: str
    data: str
    origem: str
    status: str = VIAGEM_ABERTA
    id: str | None = None
    produto: str | None = None
    unidade: str | None = None

    def __post_init__(self) -> None:
        _validar_opcao(self.status, STATUS_VIAGEM, "status")


@dataclass(frozen=True)
class Parceiro:
    """Representa um cliente ou fornecedor."""

    owner_id: str
    tipo: str
    nome: str
    nome_normalizado: str = ""
    apelidos: tuple[str, ...] = ()
    telefone: str | None = None
    lat: float | None = None
    lng: float | None = None
    id: str | None = None

    def __post_init__(self) -> None:
        _validar_opcao(self.tipo, TIPOS_PARCEIRO, "tipo")
        if isinstance(self.apelidos, str):
            raise TypeError("apelidos deve ser sequência de strings, não str")
        if not isinstance(self.apelidos, tuple):
            object.__setattr__(self, "apelidos", tuple(self.apelidos))


@dataclass(frozen=True)
class Compra:
    """Lançamento de compra de mercadoria."""

    owner_id: str
    viagem_id: str
    parceiro_id: str
    quantidade: int
    preco_unit_centavos: int
    status: str = PENDENTE
    id: str | None = None
    origem: str = ORIGEM_LANCAMENTO_NORMAL

    def __post_init__(self) -> None:
        _validar_nao_negativo(self.quantidade, "quantidade")
        _validar_int_estrito(self.preco_unit_centavos, "preco_unit_centavos")
        _validar_opcao(self.status, STATUS_LANCAMENTO, "status")
        _validar_opcao(self.origem, ORIGENS_LANCAMENTO, "origem")


@dataclass(frozen=True)
class Gasto:
    """Lançamento de gasto operacional da viagem."""

    owner_id: str
    viagem_id: str
    categoria: str
    valor_centavos: int
    comprovante_file_id: str | None = None
    status: str = PENDENTE
    id: str | None = None

    def __post_init__(self) -> None:
        _validar_int_estrito(self.valor_centavos, "valor_centavos")
        _validar_opcao(self.status, STATUS_LANCAMENTO, "status")


@dataclass(frozen=True)
class Venda:
    """Lançamento de venda de mercadoria."""

    owner_id: str
    viagem_id: str
    parceiro_id: str
    quantidade: int
    preco_unit_centavos: int
    valor_pago_centavos: int = 0
    vencimento: str | None = None
    status: str = PENDENTE
    id: str | None = None

    def __post_init__(self) -> None:
        _validar_nao_negativo(self.quantidade, "quantidade")
        _validar_int_estrito(self.preco_unit_centavos, "preco_unit_centavos")
        _validar_int_estrito(self.valor_pago_centavos, "valor_pago_centavos")
        _validar_opcao(self.status, STATUS_LANCAMENTO, "status")


@dataclass(frozen=True)
class Pagamento:
    """Pagamento recebido referente a uma venda."""

    owner_id: str
    venda_id: str
    valor_centavos: int
    data: str
    origem: str = ORIGEM_MANUAL
    id: str | None = None
    parceiro_id: str | None = None
    status: str = PENDENTE

    def __post_init__(self) -> None:
        _validar_int_estrito(self.valor_centavos, "valor_centavos")
        _validar_opcao(self.origem, ORIGENS_PAGAMENTO, "origem")
        _validar_opcao(self.status, STATUS_LANCAMENTO, "status")


@dataclass(frozen=True)
class Perda:
    """Registro de perda/quebra de mercadoria."""

    owner_id: str
    viagem_id: str
    quantidade: int
    motivo: str = ""
    status: str = PENDENTE
    id: str | None = None
    origem: str = ORIGEM_LANCAMENTO_NORMAL
    valor_centavos: int = 0

    def __post_init__(self) -> None:
        _validar_nao_negativo(self.quantidade, "quantidade")
        _validar_opcao(self.status, STATUS_LANCAMENTO, "status")
        _validar_opcao(self.origem, ORIGENS_LANCAMENTO, "origem")
        _validar_nao_negativo(self.valor_centavos, "valor_centavos")


@dataclass(frozen=True)
class Parametros:
    """Parâmetros padrão do Radar de Preço e Margem."""

    owner_id: str
    preco_venda_esperado_centavos: int
    custo_rota_centavos: int
    perda_min_bps: int
    perda_max_bps: int
    id: str | None = None

    def __post_init__(self) -> None:
        _validar_int_estrito(
            self.preco_venda_esperado_centavos, "preco_venda_esperado_centavos"
        )
        _validar_int_estrito(self.custo_rota_centavos, "custo_rota_centavos")
        _validar_bps(self.perda_min_bps, "perda_min_bps")
        _validar_bps(self.perda_max_bps, "perda_max_bps")


@dataclass(frozen=True)
class Produto:
    """Produto negociado nas viagens."""

    owner_id: str
    nome: str
    unidade: str
    id: str | None = None


def normalizar_unidade(unidade: str | None) -> str | None:
    """Normaliza unidade de medida e descarta valores sem letras (ex.: '8000')."""
    if unidade is None:
        return None
    limpa = " ".join(unidade.split()).strip()
    if not limpa or not any(ch.isalpha() for ch in limpa):
        return None
    return limpa
