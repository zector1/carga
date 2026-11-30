"""Cliente fino da Evolution API v2 (sendText e getBase64FromMediaMessage)."""

from __future__ import annotations

import base64
import os
from dataclasses import dataclass
from typing import Any

import httpx


class EvolutionError(Exception):
    """Erro ao comunicar com a Evolution API v2."""


@dataclass(frozen=True)
class MediaDownload:
    """Conteúdo binário e MIME type retornados pela Evolution API."""

    data: bytes
    mime_type: str


def _strip_data_uri(raw_b64: str, fallback_mime: str) -> tuple[str, str]:
    if raw_b64.startswith("data:") and ";base64," in raw_b64:
        header, payload = raw_b64.split(";base64,", 1)
        mime = header[5:] or fallback_mime
        return payload, mime
    return raw_b64, fallback_mime


class EvolutionClient:
    """Adaptador HTTP injetável para a Evolution API v2."""

    def __init__(
        self,
        base_url: str,
        api_key: str,
        instance: str,
        http_client: httpx.Client | None = None,
        timeout: float = 15.0,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.instance = instance
        self._owns_client = http_client is None
        self._client = http_client or httpx.Client(timeout=timeout)

    @classmethod
    def from_env(cls, instance: str | None = None) -> EvolutionClient:
        """Constrói ``EvolutionClient`` a partir das variáveis de ambiente."""
        return cls(
            base_url=os.environ["EVOLUTION_API_URL"],
            api_key=os.environ["EVOLUTION_API_KEY"],
            instance=instance or os.environ["EVOLUTION_INSTANCE"],
        )

    def close(self) -> None:
        if self._owns_client:
            self._client.close()

    def _headers(self) -> dict[str, str]:
        return {
            "apikey": self.api_key,
            "Content-Type": "application/json",
        }

    def send_text(self, number: str, text: str) -> dict[str, Any]:
        """Envia mensagem de texto 1:1 via ``POST /message/sendText/{instance}``."""
        url = f"{self.base_url}/message/sendText/{self.instance}"
        response = self._client.post(
            url,
            headers=self._headers(),
            json={"number": number, "text": text},
        )
        if response.status_code >= 400:
            raise EvolutionError(
                f"Falha sendText ({response.status_code}): {response.text}"
            )
        return response.json() if response.content else {}

    def get_base64_from_media_message(
        self,
        message_id: str,
        remote_jid: str | None = None,
        from_me: bool = False,
        convert_to_mp4: bool = False,
    ) -> MediaDownload:
        """Baixa mídia em base64 via ``POST /chat/getBase64FromMediaMessage/{instance}``."""
        url = f"{self.base_url}/chat/getBase64FromMediaMessage/{self.instance}"
        key: dict[str, Any] = {"id": message_id, "fromMe": from_me}
        if remote_jid:
            key["remoteJid"] = remote_jid

        response = self._client.post(
            url,
            headers=self._headers(),
            json={"message": {"key": key}, "convertToMp4": convert_to_mp4},
        )
        if response.status_code >= 400:
            raise EvolutionError(
                f"Falha getBase64FromMediaMessage ({response.status_code}): {response.text}"
            )
        payload = response.json()
        raw_b64 = payload.get("base64")
        if not isinstance(raw_b64, str) or not raw_b64:
            raise EvolutionError("Evolution API não retornou campo base64 válido")

        mime = payload.get("mimetype") or "audio/ogg"
        clean_b64, resolved_mime = _strip_data_uri(raw_b64, mime)
        try:
            decoded = base64.b64decode(clean_b64)
        except Exception as exc:
            raise EvolutionError("Base64 inválido retornado pela Evolution API") from exc
        return MediaDownload(data=decoded, mime_type=resolved_mime)
