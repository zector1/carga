"""Rotas REST `/api/v1/*` para o aplicativo Flutter (Carga App)."""

from __future__ import annotations

import threading
from collections import defaultdict
from contextlib import nullcontext
from datetime import datetime, timezone
from typing import Any, Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, StrictInt, field_validator, model_validator

from domain.entidades import (
    CONFIRMADO,
    ORIGEM_LANCAMENTO_NORMAL,
    ORIGEM_MANUAL,
    ORIGENS_PAGAMENTO,
    TIPO_FORNECEDOR,
    VIAGEM_ABERTA,
    VIAGEM_ENCERRADA,
    Compra,
    Pagamento,
    Parceiro,
    normalizar_unidade,
)
from domain.fiado import calcular_fiado
from domain.matching import encontrar_parceiro, normalizar_nome
from domain.viagem import MetricasViagem, ResumoViagem, calcular_metricas_viagem
from functions.common.ids import build_appwrite_id, normalizar_telefone
from functions.resumo_noturno.summary import (
    _BRT,
    _to_compra,
    _to_gasto,
    _to_pagamento,
    _to_perda,
    _to_venda,
)
from functions.webhook.handler import _tokens_match

_OWNER_LOCKS_GUARD = threading.Lock()
_OWNER_LOCKS: dict[str, threading.Lock] = {}


def get_owner_lock(owner_id: str) -> threading.Lock:
    """Obtém (ou cria) o lock em memória associado a um ``owner_id``."""
    with _OWNER_LOCKS_GUARD:
        lock = _OWNER_LOCKS.get(owner_id)
        if lock is None:
            lock = threading.Lock()
            _OWNER_LOCKS[owner_id] = lock
        return lock


class ApiError(Exception):
    """Erro HTTP padronizado para as rotas `/api/v1/*`."""

    def __init__(self, status_code: int, error: str) -> None:
        super().__init__(error)
        self.status_code = status_code
        self.error = error


router = APIRouter(prefix="/api/v1", tags=["app"])


class ParceiroCreateBody(BaseModel):
    """Payload de criação de parceiro (cliente ou fornecedor)."""

    tipo: Literal["cliente", "fornecedor"]
    nome: str
    apelidos: list[str] = Field(default_factory=list)
    telefone: str | None = None

    @field_validator("nome")
    @classmethod
    def _validate_nome(cls, value: str) -> str:
        limpo = " ".join(value.split()).strip()
        if not limpo or not normalizar_nome(limpo):
            raise ValueError("nome não pode ser vazio")
        return limpo

    @field_validator("apelidos")
    @classmethod
    def _validate_apelidos(cls, value: list[str]) -> list[str]:
        out: list[str] = []
        for item in value:
            limpo = " ".join(item.split()).strip()
            if limpo and limpo not in out:
                out.append(limpo)
        return out


class ParametrosPutBody(BaseModel):
    """Payload de atualização dos parâmetros do Radar de Preço e Margem."""

    preco_venda_esperado_centavos: StrictInt = Field(..., ge=0)
    custo_rota_centavos: StrictInt = Field(..., ge=0)
    perda_min_bps: StrictInt = Field(..., ge=0, le=10000)
    perda_max_bps: StrictInt = Field(..., ge=0, le=10000)

    @model_validator(mode="after")
    def _validate_perda_range(self) -> ParametrosPutBody:
        if self.perda_min_bps > self.perda_max_bps:
            raise ValueError("perda_min_bps deve ser <= perda_max_bps")
        return self


class CompraCreateBody(BaseModel):
    """Payload para fechar compra pelo Radar de Preço e Margem."""

    quantidade: StrictInt = Field(..., gt=0)
    preco_unit_centavos: StrictInt = Field(..., ge=0)
    parceiro_id: str | None = None
    parceiro_nome: str | None = None
    produto: str | None = None
    unidade: str | None = None
    origem_viagem: str | None = None


class ViagemCreateBody(BaseModel):
    """Payload para abrir uma nova viagem diretamente pelo aplicativo."""

    origem: str
    produto: str | None = None
    unidade: str | None = None
    data: str | None = None
    encerrar_anterior: bool = False

    @field_validator("origem")
    @classmethod
    def _validate_origem(cls, value: str) -> str:
        limpo = " ".join(value.split()).strip()
        if not limpo:
            raise ValueError("origem não pode ser vazia")
        return limpo

    @field_validator("data")
    @classmethod
    def _validate_data(cls, value: str | None) -> str | None:
        if value is None:
            return None
        limpo = value.strip()
        if not limpo:
            return None
        datetime.strptime(limpo, "%Y-%m-%d")
        return limpo


class ProdutoUpsertBody(BaseModel):
    """Payload para cadastrar ou atualizar a unidade padrão de um produto."""

    nome: str
    unidade: str

    @field_validator("nome")
    @classmethod
    def _validate_nome(cls, value: str) -> str:
        limpo = " ".join(value.split()).strip()
        if not limpo or not normalizar_nome(limpo):
            raise ValueError("nome não pode ser vazio")
        return limpo


class PagamentoCreateBody(BaseModel):
    """Payload para registrar um pagamento de fiado pelo aplicativo."""

    parceiro_id: str
    valor_centavos: StrictInt = Field(..., gt=0)
    origem: str = ORIGEM_MANUAL
    data: str | None = None
    venda_id: str | None = None

    @field_validator("parceiro_id")
    @classmethod
    def _validate_parceiro_id(cls, value: str) -> str:
        limpo = value.strip()
        if not limpo:
            raise ValueError("parceiro_id não pode ser vazio")
        return limpo

    @field_validator("data")
    @classmethod
    def _validate_data(cls, value: str | None) -> str | None:
        if value is None:
            return None
        limpo = value.strip()
        if not limpo:
            return None
        datetime.strptime(limpo, "%Y-%m-%d")
        return limpo


def _extract_api_token(request: Request) -> str | None:
    auth = request.headers.get("authorization", "").strip()
    if auth:
        if auth.lower().startswith("bearer "):
            token = auth[7:].strip()
            if token:
                return token
        else:
            return auth
    for header_name in ("x-api-token", "x-webhook-token"):
        val = request.headers.get(header_name, "").strip()
        if val:
            return val
    return None


def _parse_allowed_numbers_ordered(raw_csv: str | None) -> list[str]:
    if not raw_csv:
        return []
    ordered: list[str] = []
    for item in raw_csv.split(","):
        num = normalizar_telefone(item.strip())
        if num and num not in ordered:
            ordered.append(num)
    return ordered


def _normalizar_owner_header(raw_owner: str) -> str:
    cleaned = raw_owner.strip()
    if "@" in cleaned or any(ch.isdigit() for ch in cleaned):
        return normalizar_telefone(cleaned)
    return cleaned


def require_owner(request: Request) -> str:
    """Autentica o token da API do app e resolve/valida o ``owner_id``."""
    cfg = request.app.state.settings
    expected_token = (getattr(cfg, "app_api_token", "") or "") or (
        getattr(cfg, "webhook_token", "") or ""
    )
    provided_token = _extract_api_token(request)
    if not _tokens_match(provided_token, expected_token):
        raise ApiError(401, "unauthorized")

    allowed_ordered = _parse_allowed_numbers_ordered(getattr(cfg, "allowed_numbers", ""))
    allowed_set = set(allowed_ordered)

    raw_owner = request.headers.get("x-owner-id")
    if raw_owner is not None and raw_owner.strip():
        owner_id = _normalizar_owner_header(raw_owner)
        if not owner_id or (allowed_set and owner_id not in allowed_set):
            raise ApiError(403, "forbidden_owner")
        return owner_id

    if not allowed_ordered:
        raise ApiError(400, "missing_owner_id")
    return allowed_ordered[0]


def _row_id(row: dict[str, Any]) -> str:
    return str(row.get("$id") or row.get("id") or "")


def _row_to_parceiro(row: dict[str, Any]) -> Parceiro:
    apelidos_raw = row.get("apelidos") or ()
    apelidos = (
        tuple(str(a) for a in apelidos_raw)
        if not isinstance(apelidos_raw, str)
        else (apelidos_raw,)
    )
    return Parceiro(
        id=_row_id(row) or None,
        owner_id=str(row.get("owner_id") or ""),
        tipo=str(row.get("tipo") or ""),
        nome=str(row.get("nome") or ""),
        nome_normalizado=str(row.get("nome_normalizado") or ""),
        apelidos=apelidos,
        telefone=row.get("telefone"),
        lat=row.get("lat"),
        lng=row.get("lng"),
    )


def _validar_unidade_opcional(unidade: str | None) -> str | None:
    """Valida a unidade informada pelo app; rejeita valores sem letras (ex.: '8000')."""
    if unidade is None or not unidade.strip():
        return None
    normalizada = normalizar_unidade(unidade)
    if normalizada is None:
        raise ApiError(422, "unidade_invalida")
    return normalizada


def _resolver_e_memorizar_unidade_produto(
    repo: Any,
    owner_id: str,
    produto_limpo: str | None,
    unidade_limpa: str | None,
) -> str | None:
    """Memoriza a unidade do produto ou herda a unidade cadastrada quando omitida."""
    if not produto_limpo:
        return unidade_limpa
    if unidade_limpa is not None:
        if hasattr(repo, "upsert_produto"):
            repo.upsert_produto(owner_id, produto_limpo, unidade_limpa)
        return unidade_limpa
    if hasattr(repo, "list_produtos"):
        alvo_norm = normalizar_nome(produto_limpo)
        if alvo_norm:
            for row in repo.list_produtos(owner_id):
                if normalizar_nome(str(row.get("nome") or "")) == alvo_norm:
                    herdada = normalizar_unidade(row.get("unidade"))
                    if herdada is not None:
                        return herdada
    return None


def _serialize_produto(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": _row_id(row),
        "owner_id": str(row.get("owner_id") or ""),
        "nome": str(row.get("nome") or ""),
        "unidade": normalizar_unidade(row.get("unidade")) or str(row.get("unidade") or ""),
    }


def _serialize_viagem(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": _row_id(row),
        "owner_id": str(row.get("owner_id") or ""),
        "data": str(row.get("data") or ""),
        "origem": str(row.get("origem") or ""),
        "produto": row.get("produto"),
        "unidade": normalizar_unidade(row.get("unidade")),
        "status": str(row.get("status") or ""),
        "created_at": row.get("$createdAt") or row.get("created_at"),
        "updated_at": row.get("$updatedAt") or row.get("updated_at"),
    }


def _serialize_resumo(resumo: ResumoViagem) -> dict[str, int]:
    return {
        "total_compras_centavos": int(resumo.total_compras_centavos),
        "total_vendas_centavos": int(resumo.total_vendas_centavos),
        "total_gastos_centavos": int(resumo.total_gastos_centavos),
        "lucro_centavos": int(resumo.lucro_centavos),
        "estoque": int(resumo.estoque),
    }


def _serialize_metricas(metricas: MetricasViagem) -> dict[str, Any]:
    return {
        **_serialize_resumo(metricas.resumo),
        "qtd_comprada": int(metricas.qtd_comprada),
        "qtd_vendida": int(metricas.qtd_vendida),
        "qtd_perdida": int(metricas.qtd_perdida),
        "total_recebido_vendas_centavos": int(metricas.total_recebido_vendas_centavos),
        "total_fiado_vendas_centavos": int(metricas.total_fiado_vendas_centavos),
        "custo_medio_unit_centavos": int(metricas.custo_medio_unit_centavos),
        "valor_estoque_custo_centavos": int(metricas.valor_estoque_custo_centavos),
        "preco_empate_restante_centavos": (
            int(metricas.preco_empate_restante_centavos)
            if metricas.preco_empate_restante_centavos is not None
            else None
        ),
        "total_transferencias_saida_centavos": int(
            metricas.total_transferencias_saida_centavos
        ),
        "qtd_transferida": int(metricas.qtd_transferida),
    }


def _serialize_parceiro(row: dict[str, Any]) -> dict[str, Any]:
    apelidos_raw = row.get("apelidos") or []
    apelidos = (
        [str(a) for a in apelidos_raw]
        if not isinstance(apelidos_raw, str)
        else [apelidos_raw]
    )
    return {
        "id": _row_id(row),
        "owner_id": str(row.get("owner_id") or ""),
        "tipo": str(row.get("tipo") or ""),
        "nome": str(row.get("nome") or ""),
        "nome_normalizado": str(row.get("nome_normalizado") or ""),
        "apelidos": apelidos,
        "telefone": row.get("telefone"),
    }


def _serialize_parametros(owner_id: str, row: dict[str, Any] | None) -> dict[str, Any]:
    if row is None:
        return {
            "id": None,
            "owner_id": owner_id,
            "configurado": False,
            "preco_venda_esperado_centavos": 0,
            "custo_rota_centavos": 0,
            "perda_min_bps": 0,
            "perda_max_bps": 0,
            "created_at": None,
            "updated_at": None,
        }
    return {
        "id": _row_id(row),
        "owner_id": str(row.get("owner_id") or owner_id),
        "configurado": True,
        "preco_venda_esperado_centavos": int(row["preco_venda_esperado_centavos"]),
        "custo_rota_centavos": int(row["custo_rota_centavos"]),
        "perda_min_bps": int(row["perda_min_bps"]),
        "perda_max_bps": int(row["perda_max_bps"]),
        "created_at": row.get("$createdAt") or row.get("created_at"),
        "updated_at": row.get("$updatedAt") or row.get("updated_at"),
    }


def _serialize_compra(
    row: dict[str, Any], parceiro_nomes: dict[str, str]
) -> dict[str, Any]:
    parceiro_id = str(row.get("parceiro_id") or "")
    quantidade = int(row["quantidade"])
    preco_unit = int(row["preco_unit_centavos"])
    return {
        "id": _row_id(row),
        "tipo": "compra",
        "owner_id": str(row.get("owner_id") or ""),
        "viagem_id": str(row.get("viagem_id") or ""),
        "parceiro_id": parceiro_id,
        "parceiro_nome": parceiro_nomes.get(parceiro_id) if parceiro_id else None,
        "quantidade": quantidade,
        "preco_unit_centavos": preco_unit,
        "valor_total_centavos": quantidade * preco_unit,
        "origem": str(row.get("origem") or ORIGEM_LANCAMENTO_NORMAL),
        "status": str(row.get("status") or CONFIRMADO),
        "created_at": str(row.get("$createdAt") or row.get("created_at") or ""),
    }


def _serialize_lancamento(
    tipo: str, row: dict[str, Any], parceiro_nomes: dict[str, str]
) -> dict[str, Any]:
    if tipo == "compra":
        return _serialize_compra(row, parceiro_nomes)

    created_at = str(row.get("$createdAt") or row.get("created_at") or "")
    viagem_id = str(row.get("viagem_id") or "")
    status = str(row.get("status") or CONFIRMADO)

    if tipo == "venda":
        parceiro_id = str(row.get("parceiro_id") or "")
        quantidade = int(row["quantidade"])
        preco_unit = int(row["preco_unit_centavos"])
        return {
            "id": _row_id(row),
            "tipo": "venda",
            "viagem_id": viagem_id,
            "parceiro_id": parceiro_id,
            "parceiro_nome": parceiro_nomes.get(parceiro_id) if parceiro_id else None,
            "quantidade": quantidade,
            "preco_unit_centavos": preco_unit,
            "valor_total_centavos": quantidade * preco_unit,
            "valor_pago_centavos": int(row.get("valor_pago_centavos") or 0),
            "vencimento": row.get("vencimento"),
            "status": status,
            "created_at": created_at,
        }

    if tipo == "gasto":
        valor = int(row["valor_centavos"])
        return {
            "id": _row_id(row),
            "tipo": "gasto",
            "viagem_id": viagem_id,
            "parceiro_id": None,
            "parceiro_nome": None,
            "categoria": str(row.get("categoria") or "outros"),
            "valor_centavos": valor,
            "valor_total_centavos": valor,
            "status": status,
            "created_at": created_at,
        }

    # perda
    return {
        "id": _row_id(row),
        "tipo": "perda",
        "viagem_id": viagem_id,
        "parceiro_id": None,
        "parceiro_nome": None,
        "quantidade": int(row["quantidade"]),
        "motivo": str(row.get("motivo") or ""),
        "origem": str(row.get("origem") or ORIGEM_LANCAMENTO_NORMAL),
        "valor_centavos": int(row.get("valor_centavos") or 0),
        "status": status,
        "created_at": created_at,
    }


def _calcular_fiado_owner(repo: Any, owner_id: str):
    vendas = [
        _to_venda(r)
        for r in repo.list_lancamentos("venda", owner_id, status=CONFIRMADO)
    ]
    pagamentos = [
        _to_pagamento(r)
        for r in repo.list_lancamentos("pagamento", owner_id, status=CONFIRMADO)
    ]
    return calcular_fiado(vendas, pagamentos)


def _carregar_metricas_viagem(
    repo: Any, owner_id: str, viagem_id: str
) -> tuple[MetricasViagem, dict[str, list[dict[str, Any]]]]:
    compras_rows = repo.list_lancamentos(
        "compra", owner_id, viagem_id=viagem_id, status=CONFIRMADO
    )
    vendas_rows = repo.list_lancamentos(
        "venda", owner_id, viagem_id=viagem_id, status=CONFIRMADO
    )
    gastos_rows = repo.list_lancamentos(
        "gasto", owner_id, viagem_id=viagem_id, status=CONFIRMADO
    )
    perdas_rows = repo.list_lancamentos(
        "perda", owner_id, viagem_id=viagem_id, status=CONFIRMADO
    )
    metricas = calcular_metricas_viagem(
        [_to_compra(r) for r in compras_rows],
        [_to_venda(r) for r in vendas_rows],
        [_to_gasto(r) for r in gastos_rows],
        [_to_perda(r) for r in perdas_rows],
        viagem_id=viagem_id,
    )
    return metricas, {
        "compra": compras_rows,
        "venda": vendas_rows,
        "gasto": gastos_rows,
        "perda": perdas_rows,
    }


@router.get("/viagens/atual")
def get_viagem_atual(
    request: Request,
    owner_id: str = Depends(require_owner),
) -> dict[str, Any]:
    """Retorna a viagem aberta atual com métricas, lançamentos cronológicos e fiado total."""
    repo = request.app.state.repo
    fiado_geral = _calcular_fiado_owner(repo, owner_id)
    fiado_total = int(fiado_geral.total_em_aberto_centavos)

    viagem = repo.get_viagem_aberta(owner_id)
    if viagem is None:
        return {
            "viagem": None,
            "metricas": None,
            "lancamentos": [],
            "fiado_total_em_aberto_centavos": fiado_total,
        }

    viagem_id = _row_id(viagem)
    metricas, rows_by_tipo = _carregar_metricas_viagem(repo, owner_id, viagem_id)

    parceiros_rows = repo.list_parceiros(owner_id)
    parceiro_nomes = {
        _row_id(p): str(p.get("nome") or "")
        for p in parceiros_rows
        if _row_id(p)
    }

    lancamentos: list[dict[str, Any]] = []
    for tipo in ("compra", "venda", "gasto", "perda"):
        for row in rows_by_tipo[tipo]:
            lancamentos.append(_serialize_lancamento(tipo, row, parceiro_nomes))

    lancamentos.sort(key=lambda item: (item["created_at"], item["tipo"], item["id"]))

    return {
        "viagem": _serialize_viagem(viagem),
        "metricas": _serialize_metricas(metricas),
        "lancamentos": lancamentos,
        "fiado_total_em_aberto_centavos": fiado_total,
    }


@router.get("/viagens")
def list_viagens(
    request: Request,
    owner_id: str = Depends(require_owner),
) -> dict[str, Any]:
    """Lista o histórico de viagens do owner com resumo, métricas e lançamentos."""
    repo = request.app.state.repo
    viagens = repo.list_viagens(owner_id)
    parceiros_rows = repo.list_parceiros(owner_id)
    parceiro_nomes = {
        _row_id(p): str(p.get("nome") or "")
        for p in parceiros_rows
        if _row_id(p)
    }

    compras_por_viagem: dict[str, list[Any]] = defaultdict(list)
    vendas_por_viagem: dict[str, list[Any]] = defaultdict(list)
    gastos_por_viagem: dict[str, list[Any]] = defaultdict(list)
    perdas_por_viagem: dict[str, list[Any]] = defaultdict(list)
    lancamentos_por_viagem: dict[str, list[dict[str, Any]]] = defaultdict(list)

    for row in repo.list_lancamentos("compra", owner_id, status=CONFIRMADO):
        vid = str(row.get("viagem_id") or "")
        if vid:
            compras_por_viagem[vid].append(_to_compra(row))
            lancamentos_por_viagem[vid].append(
                _serialize_lancamento("compra", row, parceiro_nomes)
            )
    for row in repo.list_lancamentos("venda", owner_id, status=CONFIRMADO):
        vid = str(row.get("viagem_id") or "")
        if vid:
            vendas_por_viagem[vid].append(_to_venda(row))
            lancamentos_por_viagem[vid].append(
                _serialize_lancamento("venda", row, parceiro_nomes)
            )
    for row in repo.list_lancamentos("gasto", owner_id, status=CONFIRMADO):
        vid = str(row.get("viagem_id") or "")
        if vid:
            gastos_por_viagem[vid].append(_to_gasto(row))
    for row in repo.list_lancamentos("perda", owner_id, status=CONFIRMADO):
        vid = str(row.get("viagem_id") or "")
        if vid:
            perdas_por_viagem[vid].append(_to_perda(row))

    itens: list[dict[str, Any]] = []
    for viagem in viagens:
        vid = _row_id(viagem)
        metricas = calcular_metricas_viagem(
            compras_por_viagem[vid],
            vendas_por_viagem[vid],
            gastos_por_viagem[vid],
            perdas_por_viagem[vid],
            viagem_id=vid,
        )
        lancs = sorted(
            lancamentos_por_viagem[vid],
            key=lambda item: (item["created_at"], item["tipo"], item["id"]),
        )
        itens.append(
            {
                **_serialize_viagem(viagem),
                "resumo": _serialize_resumo(metricas.resumo),
                "metricas": _serialize_metricas(metricas),
                "lancamentos": lancs,
            }
        )

    return {"viagens": itens}


@router.post("/viagens", status_code=201)
def create_viagem(
    body: ViagemCreateBody,
    request: Request,
    owner_id: str = Depends(require_owner),
) -> JSONResponse:
    """Abre uma nova viagem pelo aplicativo (opcionalmente encerrando a anterior)."""
    repo = request.app.state.repo
    mem_lock = get_owner_lock(owner_id)

    with mem_lock:
        db_lock = (
            repo.owner_lock(owner_id)
            if hasattr(repo, "owner_lock")
            else nullcontext()
        )
        with db_lock:
            atual = repo.get_viagem_aberta(owner_id)
            if atual is not None:
                if not body.encerrar_anterior:
                    raise ApiError(409, "viagem_ja_aberta")
                repo.update_record(
                    "viagem", _row_id(atual), {"status": VIAGEM_ENCERRADA}
                )

            agora_brt = datetime.now(timezone.utc).astimezone(_BRT)
            data_viagem = body.data or agora_brt.strftime("%Y-%m-%d")
            produto_limpo = (body.produto or "").strip() or None
            unidade_limpa = _validar_unidade_opcional(body.unidade)
            unidade_limpa = _resolver_e_memorizar_unidade_produto(
                repo, owner_id, produto_limpo, unidade_limpa
            )

            viagem_id = build_appwrite_id(
                f"viagem_{owner_id}_app_{uuid4().hex[:16]}"
            )
            viagem = repo.create_record_idempotent(
                "viagem",
                viagem_id,
                {
                    "owner_id": owner_id,
                    "data": data_viagem,
                    "origem": body.origem,
                    "produto": produto_limpo,
                    "unidade": unidade_limpa,
                    "status": VIAGEM_ABERTA,
                },
            )
            metricas, _ = _carregar_metricas_viagem(repo, owner_id, viagem_id)

    return JSONResponse(
        content={
            "ok": True,
            "viagem": _serialize_viagem(viagem),
            "metricas": _serialize_metricas(metricas),
        },
        status_code=201,
    )


def _build_fiado_response(repo: Any, owner_id: str) -> dict[str, Any]:
    """Monta o consolidado de fiado em aberto e por cliente ordenado."""
    fiado = _calcular_fiado_owner(repo, owner_id)

    parceiros_by_id = {
        _row_id(p): p for p in repo.list_parceiros(owner_id) if _row_id(p)
    }

    clientes: list[dict[str, Any]] = []
    for item in fiado.por_cliente.values():
        parceiro = parceiros_by_id.get(item.parceiro_id)
        nome = (
            str(parceiro.get("nome") or item.parceiro_id)
            if parceiro is not None
            else item.parceiro_id
        )
        telefone = parceiro.get("telefone") if parceiro is not None else None
        clientes.append(
            {
                "parceiro_id": item.parceiro_id,
                "nome": nome,
                "telefone": telefone,
                "total_vendido_centavos": int(item.total_vendido_centavos),
                "total_pago_na_venda_centavos": int(item.total_pago_na_venda_centavos),
                "total_pagamentos_centavos": int(item.total_pagamentos_centavos),
                "saldo_devedor_centavos": int(item.saldo_devedor_centavos),
                "credito_centavos": int(item.credito_centavos),
            }
        )

    clientes.sort(
        key=lambda c: (
            -c["saldo_devedor_centavos"],
            -c["credito_centavos"],
            c["nome"].lower(),
        )
    )

    return {
        "total_em_aberto_centavos": int(fiado.total_em_aberto_centavos),
        "clientes": clientes,
    }


@router.get("/fiado")
def get_fiado(
    request: Request,
    owner_id: str = Depends(require_owner),
) -> dict[str, Any]:
    """Retorna o consolidado de fiado em aberto e por cliente."""
    repo = request.app.state.repo
    return _build_fiado_response(repo, owner_id)


@router.post("/pagamentos", status_code=201)
def create_pagamento(
    body: PagamentoCreateBody,
    request: Request,
    owner_id: str = Depends(require_owner),
) -> JSONResponse:
    """Registra um pagamento de fiado confirmado e retorna o consolidado atualizado."""
    origem_limpa = body.origem.strip().lower()
    if origem_limpa not in ORIGENS_PAGAMENTO:
        raise ApiError(422, "origem_invalida")

    repo = request.app.state.repo
    mem_lock = get_owner_lock(owner_id)

    with mem_lock:
        db_lock = (
            repo.owner_lock(owner_id)
            if hasattr(repo, "owner_lock")
            else nullcontext()
        )
        with db_lock:
            parceiro_row = repo.get_record("parceiro", body.parceiro_id)
            if (
                parceiro_row is None
                or str(parceiro_row.get("owner_id") or "") != owner_id
            ):
                raise ApiError(404, "parceiro_not_found")
            parceiro_id = _row_id(parceiro_row) or body.parceiro_id

            data_pagamento = body.data or datetime.now(timezone.utc).astimezone(
                _BRT
            ).strftime("%Y-%m-%d")

            venda_id_resolvida = (body.venda_id or "").strip()
            if not venda_id_resolvida:
                vendas_parceiro = [
                    v
                    for v in repo.list_lancamentos(
                        "venda", owner_id, status=CONFIRMADO
                    )
                    if str(v.get("parceiro_id") or "") == parceiro_id
                ]
                if vendas_parceiro:
                    vendas_parceiro.sort(
                        key=lambda v: str(
                            v.get("$createdAt") or v.get("created_at") or ""
                        )
                    )
                    venda_id_resolvida = _row_id(vendas_parceiro[-1])

            ent = Pagamento(
                owner_id=owner_id,
                venda_id=venda_id_resolvida,
                parceiro_id=parceiro_id,
                valor_centavos=body.valor_centavos,
                data=data_pagamento,
                origem=origem_limpa,
                status=CONFIRMADO,
            )
            pagamento_id = build_appwrite_id(
                f"pagamento_{owner_id}_app_{uuid4().hex[:16]}"
            )
            pagamento_row = repo.create_record_idempotent(
                "pagamento",
                pagamento_id,
                {
                    "owner_id": ent.owner_id,
                    "venda_id": ent.venda_id,
                    "parceiro_id": ent.parceiro_id,
                    "valor_centavos": ent.valor_centavos,
                    "data": ent.data,
                    "origem": ent.origem,
                    "status": ent.status,
                },
            )
            fiado_payload = _build_fiado_response(repo, owner_id)

    return JSONResponse(
        status_code=201,
        content={
            "ok": True,
            "pagamento": {
                "id": _row_id(pagamento_row) or pagamento_id,
                "owner_id": owner_id,
                "parceiro_id": parceiro_id,
                "venda_id": venda_id_resolvida,
                "valor_centavos": int(ent.valor_centavos),
                "data": ent.data,
                "origem": ent.origem,
                "status": ent.status,
                "created_at": str(
                    pagamento_row.get("$createdAt")
                    or pagamento_row.get("created_at")
                    or ""
                ),
            },
            "fiado": fiado_payload,
        },
    )


@router.get("/parceiros")
def list_parceiros(
    request: Request,
    tipo: Literal["cliente", "fornecedor"] | None = Query(default=None),
    owner_id: str = Depends(require_owner),
) -> dict[str, Any]:
    """Lista parceiros do owner com filtro opcional por tipo."""
    repo = request.app.state.repo
    rows = repo.list_parceiros(owner_id)
    if tipo is not None:
        rows = [r for r in rows if r.get("tipo") == tipo]
    parceiros = [_serialize_parceiro(r) for r in rows]
    parceiros.sort(key=lambda p: (p["nome"].lower(), p["id"]))
    return {"parceiros": parceiros}


@router.post("/parceiros", status_code=201)
def create_parceiro(
    body: ParceiroCreateBody,
    request: Request,
    owner_id: str = Depends(require_owner),
) -> JSONResponse:
    """Cadastra um parceiro de forma idempotente pelo nome normalizado."""
    repo = request.app.state.repo
    nome_norm = normalizar_nome(body.nome)
    doc_id = build_appwrite_id(f"parceiro_{owner_id}_{body.tipo}_{nome_norm}")
    telefone = body.telefone.strip() if isinstance(body.telefone, str) else None
    if telefone == "":
        telefone = None

    row = repo.create_record_idempotent(
        "parceiro",
        doc_id,
        {
            "owner_id": owner_id,
            "tipo": body.tipo,
            "nome": body.nome,
            "nome_normalizado": nome_norm,
            "apelidos": body.apelidos,
            "telefone": telefone,
        },
    )
    return JSONResponse(
        content={"ok": True, "parceiro": _serialize_parceiro(row)},
        status_code=201,
    )


@router.get("/parametros")
def get_parametros(
    request: Request,
    owner_id: str = Depends(require_owner),
) -> dict[str, Any]:
    """Retorna os parâmetros salvos do Radar (ou zeros com ``configurado=False``)."""
    repo = request.app.state.repo
    row = repo.get_parametros(owner_id)
    return _serialize_parametros(owner_id, row)


@router.put("/parametros")
def put_parametros(
    body: ParametrosPutBody,
    request: Request,
    owner_id: str = Depends(require_owner),
) -> dict[str, Any]:
    """Salva ou atualiza os parâmetros do Radar de Preço e Margem."""
    repo = request.app.state.repo
    row = repo.upsert_parametros(
        owner_id=owner_id,
        preco_venda_esperado_centavos=body.preco_venda_esperado_centavos,
        custo_rota_centavos=body.custo_rota_centavos,
        perda_min_bps=body.perda_min_bps,
        perda_max_bps=body.perda_max_bps,
    )
    return _serialize_parametros(owner_id, row)


@router.get("/produtos")
def list_produtos(
    request: Request,
    owner_id: str = Depends(require_owner),
) -> dict[str, Any]:
    """Lista os produtos e unidades padrão cadastrados para o owner."""
    repo = request.app.state.repo
    rows = repo.list_produtos(owner_id) if hasattr(repo, "list_produtos") else []
    produtos = [_serialize_produto(r) for r in rows]
    produtos.sort(key=lambda p: (p["nome"].lower(), p["id"]))
    return {"produtos": produtos}


@router.put("/produtos")
def put_produto(
    body: ProdutoUpsertBody,
    request: Request,
    owner_id: str = Depends(require_owner),
) -> dict[str, Any]:
    """Cadastra ou atualiza a unidade padrão de um produto."""
    repo = request.app.state.repo
    unidade_limpa = _validar_unidade_opcional(body.unidade)
    if unidade_limpa is None:
        raise ApiError(422, "unidade_invalida")
    row = repo.upsert_produto(owner_id, body.nome, unidade_limpa)
    return {"ok": True, "produto": _serialize_produto(row)}


@router.post("/compras", status_code=201)
def create_compra(
    body: CompraCreateBody,
    request: Request,
    owner_id: str = Depends(require_owner),
) -> JSONResponse:
    """Registra uma compra confirmada pelo Radar, abrindo viagem se necessário."""
    repo = request.app.state.repo
    mem_lock = get_owner_lock(owner_id)

    with mem_lock:
        db_lock = (
            repo.owner_lock(owner_id)
            if hasattr(repo, "owner_lock")
            else nullcontext()
        )
        with db_lock:
            produto_limpo = (body.produto or "").strip() or None
            unidade_limpa = _validar_unidade_opcional(body.unidade)
            unidade_limpa = _resolver_e_memorizar_unidade_produto(
                repo, owner_id, produto_limpo, unidade_limpa
            )
            origem_limpa = (body.origem_viagem or "").strip() or None

            viagem = repo.get_viagem_aberta(owner_id)
            if viagem is None:
                agora_brt = datetime.now(timezone.utc).astimezone(_BRT)
                viagem_id = build_appwrite_id(
                    f"viagem_{owner_id}_app_{uuid4().hex[:16]}"
                )
                viagem = repo.create_record_idempotent(
                    "viagem",
                    viagem_id,
                    {
                        "owner_id": owner_id,
                        "data": agora_brt.strftime("%Y-%m-%d"),
                        "origem": origem_limpa
                        or f"Viagem {agora_brt.strftime('%d/%m')}",
                        "produto": produto_limpo,
                        "unidade": unidade_limpa,
                        "status": VIAGEM_ABERTA,
                    },
                )
            else:
                viagem_id = _row_id(viagem)
                updates: dict[str, Any] = {}
                if not (viagem.get("produto") or "").strip() and produto_limpo:
                    updates["produto"] = produto_limpo
                if not (viagem.get("unidade") or "").strip() and unidade_limpa:
                    updates["unidade"] = unidade_limpa
                if updates:
                    viagem = repo.update_record("viagem", viagem_id, updates)

            parceiro_nomes: dict[str, str] = {
                _row_id(p): str(p.get("nome") or "")
                for p in repo.list_parceiros(owner_id)
                if _row_id(p)
            }

            parceiro_id_informado = (body.parceiro_id or "").strip()
            parceiro_nome_informado = " ".join((body.parceiro_nome or "").split()).strip()
            resolved_parceiro_id = ""

            if parceiro_id_informado:
                parceiro_row = repo.get_record("parceiro", parceiro_id_informado)
                if (
                    parceiro_row is None
                    or str(parceiro_row.get("owner_id") or "") != owner_id
                ):
                    raise ApiError(404, "parceiro_not_found")
                resolved_parceiro_id = _row_id(parceiro_row)
                parceiro_nomes[resolved_parceiro_id] = str(
                    parceiro_row.get("nome") or ""
                )
            elif parceiro_nome_informado:
                parceiros_owner = [
                    _row_to_parceiro(r) for r in repo.list_parceiros(owner_id)
                ]
                resultado = encontrar_parceiro(
                    parceiro_nome_informado,
                    parceiros_owner,
                    tipo=TIPO_FORNECEDOR,
                )
                if resultado.parceiro is not None and resultado.parceiro.id:
                    resolved_parceiro_id = resultado.parceiro.id
                    parceiro_nomes[resolved_parceiro_id] = resultado.parceiro.nome
                else:
                    nome_norm = normalizar_nome(parceiro_nome_informado)
                    if nome_norm:
                        p_doc_id = build_appwrite_id(
                            f"parceiro_{owner_id}_{TIPO_FORNECEDOR}_{nome_norm}"
                        )
                        p_row = repo.create_record_idempotent(
                            "parceiro",
                            p_doc_id,
                            {
                                "owner_id": owner_id,
                                "tipo": TIPO_FORNECEDOR,
                                "nome": parceiro_nome_informado,
                                "nome_normalizado": nome_norm,
                                "apelidos": [],
                            },
                        )
                        resolved_parceiro_id = _row_id(p_row) or p_doc_id
                        parceiro_nomes[resolved_parceiro_id] = str(
                            p_row.get("nome") or parceiro_nome_informado
                        )

            ent = Compra(
                owner_id=owner_id,
                viagem_id=viagem_id,
                parceiro_id=resolved_parceiro_id,
                quantidade=body.quantidade,
                preco_unit_centavos=body.preco_unit_centavos,
                origem=ORIGEM_LANCAMENTO_NORMAL,
                status=CONFIRMADO,
            )
            compra_doc_id = build_appwrite_id(f"compra_app_{uuid4().hex[:16]}")
            compra_row = repo.create_record_idempotent(
                "compra",
                compra_doc_id,
                {
                    "owner_id": ent.owner_id,
                    "viagem_id": ent.viagem_id,
                    "parceiro_id": ent.parceiro_id,
                    "quantidade": ent.quantidade,
                    "preco_unit_centavos": ent.preco_unit_centavos,
                    "origem": ent.origem,
                    "status": ent.status,
                },
            )
            metricas, _ = _carregar_metricas_viagem(repo, owner_id, viagem_id)

    return JSONResponse(
        content={
            "ok": True,
            "compra": _serialize_compra(compra_row, parceiro_nomes),
            "viagem": _serialize_viagem(viagem),
            "metricas": _serialize_metricas(metricas),
        },
        status_code=201,
    )
