"""Extrator estruturado via Gemini Flash com validação estrita de inteiros."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from typing import Any, Literal

from google import genai
from google.genai import types
from pydantic import BaseModel, Field

TIPOS_EXTRATO = frozenset({"compra", "venda", "gasto", "perda", "pagamento"})

_SYSTEM_INSTRUCTION = (
    "Você é um extrator estruturado de lançamentos para um sistema de carga agrícola. "
    "Extraia apenas os fatos da mensagem em português do Brasil para JSON. "
    "Todos os valores monetários devem ser convertidos para CENTAVOS inteiros (ex.: R$ 2,15 -> 215). "
    "Todas as quantidades devem ser números inteiros. "
    "Nunca faça totais nem cálculos financeiros; apenas extraia quantidade, preço unitário em centavos, "
    "valor em centavos, parceiro_nome, categoria e motivo."
)


class ExtractionValidationError(ValueError):
    """Erro quando o JSON retornado pelo LLM viola o contrato estrito."""


class ItemExtraidoSchema(BaseModel):
    """Schema Pydantic para o ``response_schema`` do Gemini."""

    produto: str | None = Field(default=None, description="Nome do produto, se mencionado.")
    quantidade: int | None = Field(default=None, description="Quantidade inteira.")
    preco_unit_centavos: int | None = Field(
        default=None, description="Preço unitário em centavos (inteiro)."
    )
    valor_centavos: int | None = Field(
        default=None, description="Valor total de gasto/pagamento em centavos (inteiro)."
    )


class ExtracaoSchema(BaseModel):
    """Schema Pydantic principal passado ao ``response_schema`` do Gemini."""

    tipo: Literal["compra", "venda", "gasto", "perda", "pagamento"]
    itens: list[ItemExtraidoSchema] = Field(default_factory=list)
    parceiro_nome: str | None = Field(default=None)
    categoria: str | None = Field(default=None)
    motivo: str | None = Field(default=None)
    valor_centavos: int | None = Field(default=None)
    valor_pago_centavos: int | None = Field(default=None)
    vencimento: str | None = Field(default=None)
    transcricao: str | None = Field(default=None)


@dataclass(frozen=True)
class ItemExtraido:
    """Item validado (garantia de ``int`` estrito em quantidades e centavos)."""

    produto: str | None = None
    quantidade: int | None = None
    preco_unit_centavos: int | None = None
    valor_centavos: int | None = None


@dataclass(frozen=True)
class ExtracaoResultado:
    """Resultado validado da extração do LLM."""

    tipo: str
    itens: tuple[ItemExtraido, ...]
    parceiro_nome: str | None = None
    categoria: str | None = None
    motivo: str | None = None
    valor_centavos: int | None = None
    valor_pago_centavos: int | None = None
    vencimento: str | None = None
    transcricao: str | None = None
    raw_json: dict[str, Any] | None = None


def _require_optional_int(
    value: Any,
    field_name: str,
    *,
    allow_zero: bool = True,
) -> int | None:
    if value is None:
        return None
    if type(value) is not int:
        raise ExtractionValidationError(
            f"Campo '{field_name}' deve ser int estrito (recebido {type(value).__name__}: {value!r})"
        )
    if allow_zero and value < 0:
        raise ExtractionValidationError(
            f"Campo '{field_name}' deve ser >= 0 (recebido {value})"
        )
    if not allow_zero and value <= 0:
        raise ExtractionValidationError(
            f"Campo '{field_name}' deve ser > 0 (recebido {value})"
        )
    return value


def validar_json_extracao(raw: str | dict[str, Any]) -> ExtracaoResultado:
    """Valida JSON bruto do LLM rejeitando ``float``, ``bool`` e strings numéricas."""
    if isinstance(raw, str):
        try:
            payload = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ExtractionValidationError("JSON inválido retornado pelo LLM") from exc
    elif isinstance(raw, dict):
        payload = raw
    else:
        raise ExtractionValidationError("Resposta do LLM deve ser JSON objeto")

    if not isinstance(payload, dict):
        raise ExtractionValidationError("Payload do LLM deve ser um objeto JSON")

    tipo = payload.get("tipo")
    if not isinstance(tipo, str) or tipo not in TIPOS_EXTRATO:
        raise ExtractionValidationError(f"Tipo inválido no JSON do LLM: {tipo!r}")

    itens_raw = payload.get("itens")
    if itens_raw is None:
        itens_raw = []
    if not isinstance(itens_raw, list):
        raise ExtractionValidationError("Campo 'itens' deve ser uma lista")

    itens_validados: list[ItemExtraido] = []
    for idx, item_raw in enumerate(itens_raw):
        if not isinstance(item_raw, dict):
            raise ExtractionValidationError(f"Item {idx} deve ser um objeto")
        qtd = _require_optional_int(
            item_raw.get("quantidade"),
            f"itens[{idx}].quantidade",
            allow_zero=False,
        )
        preco = _require_optional_int(
            item_raw.get("preco_unit_centavos"),
            f"itens[{idx}].preco_unit_centavos",
            allow_zero=True,
        )
        val = _require_optional_int(
            item_raw.get("valor_centavos"),
            f"itens[{idx}].valor_centavos",
            allow_zero=True,
        )
        produto = item_raw.get("produto")
        if produto is not None and not isinstance(produto, str):
            raise ExtractionValidationError(f"itens[{idx}].produto deve ser str")
        itens_validados.append(
            ItemExtraido(
                produto=produto,
                quantidade=qtd,
                preco_unit_centavos=preco,
                valor_centavos=val,
            )
        )

    valor_centavos = _require_optional_int(
        payload.get("valor_centavos"), "valor_centavos", allow_zero=True
    )
    valor_pago_centavos = _require_optional_int(
        payload.get("valor_pago_centavos"), "valor_pago_centavos", allow_zero=True
    )

    if tipo in {"compra", "venda"}:
        if not itens_validados:
            raise ExtractionValidationError(f"'{tipo}' exige ao menos um item")
        for idx, item in enumerate(itens_validados):
            if item.quantidade is None or item.preco_unit_centavos is None:
                raise ExtractionValidationError(
                    f"'{tipo}' exige quantidade e preco_unit_centavos inteiros no item {idx}"
                )

    elif tipo == "perda":
        if not itens_validados or any(item.quantidade is None for item in itens_validados):
            raise ExtractionValidationError("'perda' exige quantidade inteira > 0")

    elif tipo in {"gasto", "pagamento"}:
        has_top_valor = valor_centavos is not None
        has_item_valor = bool(itens_validados) and all(
            item.valor_centavos is not None for item in itens_validados
        )
        if not has_top_valor and not has_item_valor:
            raise ExtractionValidationError(f"'{tipo}' exige valor_centavos inteiro")

    parceiro_nome = payload.get("parceiro_nome")
    categoria = payload.get("categoria")
    motivo = payload.get("motivo")
    vencimento = payload.get("vencimento")
    transcricao = payload.get("transcricao")

    for nome_campo, valor_campo in (
        ("parceiro_nome", parceiro_nome),
        ("categoria", categoria),
        ("motivo", motivo),
        ("vencimento", vencimento),
        ("transcricao", transcricao),
    ):
        if valor_campo is not None and not isinstance(valor_campo, str):
            raise ExtractionValidationError(f"Campo '{nome_campo}' deve ser str")

    return ExtracaoResultado(
        tipo=tipo,
        itens=tuple(itens_validados),
        parceiro_nome=parceiro_nome,
        categoria=categoria,
        motivo=motivo,
        valor_centavos=valor_centavos,
        valor_pago_centavos=valor_pago_centavos,
        vencimento=vencimento,
        transcricao=transcricao,
        raw_json=payload,
    )


class GeminiExtractor:
    """Adaptador fino do ``google-genai`` para extração JSON de texto e áudio."""

    def __init__(
        self,
        client: Any = None,
        model: str | None = None,
        api_key: str | None = None,
    ) -> None:
        self.model = model or os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
        if client is not None:
            self._client = client
        else:
            key = api_key or os.environ["GEMINI_API_KEY"]
            self._client = genai.Client(api_key=key)

    @classmethod
    def from_env(cls) -> GeminiExtractor:
        return cls(
            api_key=os.environ["GEMINI_API_KEY"],
            model=os.environ.get("GEMINI_MODEL", "gemini-2.5-flash"),
        )

    def _generate(self, contents: Any) -> ExtracaoResultado:
        response = self._client.models.generate_content(
            model=self.model,
            contents=contents,
            config=types.GenerateContentConfig(
                system_instruction=_SYSTEM_INSTRUCTION,
                response_mime_type="application/json",
                response_schema=ExtracaoSchema,
                temperature=0.0,
            ),
        )
        raw_text = getattr(response, "text", None)
        if isinstance(raw_text, str) and raw_text.strip():
            return validar_json_extracao(raw_text)

        parsed = getattr(response, "parsed", None)
        if parsed is not None:
            data = parsed.model_dump() if hasattr(parsed, "model_dump") else dict(parsed)
            return validar_json_extracao(data)

        raise ExtractionValidationError("Gemini retornou resposta vazia")

    def extract_from_text(self, text: str) -> ExtracaoResultado:
        return self._generate(text)

    def extract_from_audio(
        self, audio_bytes: bytes, mime_type: str = "audio/ogg"
    ) -> ExtracaoResultado:
        audio_part = types.Part.from_bytes(data=audio_bytes, mime_type=mime_type)
        return self._generate(
            [
                "Transcreva e extraia o lançamento deste áudio conforme o schema.",
                audio_part,
            ]
        )
