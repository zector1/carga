"""Aplicação FastAPI para o bot de carga via Evolution API v2 e Postgres."""

from __future__ import annotations

import inspect
import logging
import os
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager, nullcontext
from dataclasses import dataclass
from types import SimpleNamespace
from typing import Any

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from fastapi import BackgroundTasks, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from api.routes_app import ApiError, get_owner_lock
from api.routes_app import router as app_router
from functions.common.evolution_client import EvolutionClient
from functions.common.gemini_extractor import GeminiExtractor
from functions.processar.processor import processar_mensagem
from functions.resumo_noturno.summary import gerar_e_enviar_resumos
from functions.webhook.handler import _extrair_token, _tokens_match, processar_webhook

logger = logging.getLogger(__name__)
_get_owner_lock = get_owner_lock


def _parse_bool_env(raw: str | None, default: bool = True) -> bool:
    if raw is None or not raw.strip():
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    """Configurações da aplicação carregadas via variáveis de ambiente."""

    database_url: str = ""
    webhook_token: str = ""
    app_api_token: str = ""
    cors_origins: str = ""
    allowed_numbers: str = ""
    evolution_api_url: str = ""
    evolution_api_key: str = ""
    evolution_instance: str = "carga"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"
    enable_scheduler: bool = True

    @classmethod
    def from_env(cls) -> Settings:
        """Constrói ``Settings`` a partir de ``os.environ``."""
        return cls(
            database_url=os.environ.get("DATABASE_URL", ""),
            webhook_token=os.environ.get("WEBHOOK_TOKEN", ""),
            app_api_token=os.environ.get("APP_API_TOKEN", ""),
            cors_origins=os.environ.get("CORS_ORIGINS", ""),
            allowed_numbers=os.environ.get("ALLOWED_NUMBERS", ""),
            evolution_api_url=os.environ.get("EVOLUTION_API_URL", ""),
            evolution_api_key=os.environ.get("EVOLUTION_API_KEY", ""),
            evolution_instance=os.environ.get("EVOLUTION_INSTANCE", "carga"),
            gemini_api_key=os.environ.get("GEMINI_API_KEY", ""),
            gemini_model=os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite"),
            enable_scheduler=_parse_bool_env(
                os.environ.get("ENABLE_SCHEDULER"),
                default=True,
            ),
        )


class _WebhookRepoProxy:
    """Proxy fino sobre ``repo`` para redirecionar ``trigger_processar`` a ``BackgroundTasks``."""

    def __init__(
        self,
        repo: Any,
        on_trigger: Callable[[str, dict[str, Any]], Any],
    ) -> None:
        self._repo = repo
        self._on_trigger = on_trigger

    def trigger_processar(self, function_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        self._on_trigger(function_id, payload)
        return {"function_id": function_id, "queued": True}

    def __getattr__(self, name: str) -> Any:
        return getattr(self._repo, name)


def _run_processar_bg(
    payload: dict[str, Any],
    repo: Any,
    evolution: Any,
    gemini: Any,
) -> None:
    """Executa o processamento assíncrono de mensagem com serialização por owner."""
    owner_id = str(payload.get("owner_id") or "")
    mem_lock = _get_owner_lock(owner_id) if owner_id else nullcontext()
    try:
        with mem_lock:
            db_lock = (
                repo.owner_lock(owner_id)
                if owner_id and hasattr(repo, "owner_lock")
                else nullcontext()
            )
            with db_lock:
                processar_mensagem(payload, repo, evolution, gemini)
    except Exception:
        logger.exception(
            "Erro ao processar mensagem em background (mensagem_id=%s)",
            payload.get("mensagem_id"),
        )


def _run_resumo_noturno_job(
    repo: Any,
    evolution: Any,
    allowed_numbers_csv: str,
) -> None:
    """Executa o job agendado de resumo noturno com tratamento seguro de falhas."""
    try:
        gerar_e_enviar_resumos(
            repo,
            evolution,
            allowed_numbers_csv=allowed_numbers_csv,
        )
    except Exception:
        logger.exception("Erro ao executar job agendado de resumo noturno")


def create_app(
    repo: Any = None,
    evolution: Any = None,
    gemini: Any = None,
    settings: Settings | None = None,
    enable_scheduler: bool | None = None,
) -> FastAPI:
    """Factory FastAPI com dependências injetáveis para produção e testes."""

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        cfg = settings or Settings.from_env()
        owns_repo = repo is None
        owns_evolution = evolution is None

        if repo is None:
            if not cfg.database_url:
                raise RuntimeError("DATABASE_URL é obrigatório quando repo não é fornecido")
            from api.postgres_repo import PostgresRepo, ensure_database_exists

            ensure_database_exists(cfg.database_url)
            app_repo = PostgresRepo(cfg.database_url)
            app_repo.ensure_schema()
        else:
            app_repo = repo

        app_evolution = (
            EvolutionClient(
                base_url=cfg.evolution_api_url,
                api_key=cfg.evolution_api_key,
                instance=cfg.evolution_instance,
            )
            if evolution is None
            else evolution
        )

        app_gemini = (
            GeminiExtractor(
                api_key=cfg.gemini_api_key,
                model=cfg.gemini_model,
            )
            if gemini is None
            else gemini
        )

        scheduler_enabled = (
            cfg.enable_scheduler if enable_scheduler is None else enable_scheduler
        )
        scheduler: BackgroundScheduler | None = None
        if scheduler_enabled:
            scheduler = BackgroundScheduler(timezone="America/Sao_Paulo")
            scheduler.add_job(
                _run_resumo_noturno_job,
                trigger=CronTrigger(hour=20, minute=0, timezone="America/Sao_Paulo"),
                args=[app_repo, app_evolution, cfg.allowed_numbers],
                id="resumo_noturno",
                replace_existing=True,
            )
            scheduler.start()

        app.state.settings = cfg
        app.state.repo = app_repo
        app.state.evolution = app_evolution
        app.state.gemini = app_gemini
        app.state.scheduler = scheduler

        try:
            yield
        finally:
            if scheduler is not None:
                scheduler.shutdown(wait=False)
            if owns_evolution and hasattr(app_evolution, "close"):
                app_evolution.close()
            if owns_repo and hasattr(app_repo, "close"):
                app_repo.close()

    fastapi_kwargs: dict[str, Any] = {
        "title": "Carga WhatsApp Bot API",
        "lifespan": lifespan,
    }
    if "telemetry" in inspect.signature(FastAPI.__init__).parameters:
        fastapi_kwargs["telemetry"] = {
            "tracing": False,
            "metrics": False,
            "logs": False,
            "operation_spans": False,
        }

    app = FastAPI(**fastapi_kwargs)

    cfg_cors = settings or Settings.from_env()
    allow_origins = [
        origin.strip()
        for origin in (cfg_cors.cors_origins or "").split(",")
        if origin.strip()
    ]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=allow_origins,
        allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$",
        allow_methods=["GET", "POST", "PUT", "OPTIONS"],
        allow_headers=[
            "Authorization",
            "Content-Type",
            "X-Api-Token",
            "X-Owner-Id",
            "X-Webhook-Token",
        ],
    )

    @app.exception_handler(ApiError)
    async def handle_api_error(_request: Request, exc: ApiError) -> JSONResponse:
        return JSONResponse(
            content={"ok": False, "error": exc.error},
            status_code=exc.status_code,
        )

    app.include_router(app_router)

    @app.get("/health")
    def health(request: Request) -> JSONResponse:
        try:
            ok = bool(request.app.state.repo.ping())
        except Exception:
            logger.exception("Falha no ping do banco de dados")
            ok = False
        if not ok:
            return JSONResponse(content={"ok": False, "db": "error"}, status_code=503)
        return JSONResponse(content={"ok": True, "db": "ok"}, status_code=200)

    @app.post("/webhook")
    async def webhook(
        request: Request,
        background_tasks: BackgroundTasks,
    ) -> JSONResponse:
        body = await request.body()
        req_proxy = SimpleNamespace(
            body=body,
            headers=dict(request.headers),
            query=dict(request.query_params),
        )
        cfg: Settings = request.app.state.settings
        app_repo = request.app.state.repo
        app_evolution = request.app.state.evolution
        app_gemini = request.app.state.gemini

        repo_proxy = _WebhookRepoProxy(
            app_repo,
            on_trigger=lambda _fn, payload: background_tasks.add_task(
                _run_processar_bg,
                payload,
                app_repo,
                app_evolution,
                app_gemini,
            ),
        )
        status_code, resp_body = processar_webhook(
            req_proxy,
            repo_proxy,
            webhook_token=cfg.webhook_token,
            allowed_numbers_csv=cfg.allowed_numbers,
            processar_function_id="processar",
        )
        return JSONResponse(content=resp_body, status_code=status_code)

    @app.post("/admin/resumo-noturno")
    def admin_resumo_noturno(request: Request) -> JSONResponse:
        cfg: Settings = request.app.state.settings
        req_proxy = SimpleNamespace(
            headers=dict(request.headers),
            query=dict(request.query_params),
        )
        provided_token = _extrair_token(req_proxy)
        if not _tokens_match(provided_token, cfg.webhook_token):
            return JSONResponse(
                content={"ok": False, "error": "unauthorized"},
                status_code=401,
            )

        resultados = gerar_e_enviar_resumos(
            request.app.state.repo,
            request.app.state.evolution,
            allowed_numbers_csv=cfg.allowed_numbers,
        )
        return JSONResponse(
            content={"ok": True, "enviados": len(resultados)},
            status_code=200,
        )

    return app
