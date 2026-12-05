# Carga

Sistema de controle de viagens, compras, vendas, perdas, fiado e simulação de margem com zero digitação via WhatsApp.

Consulte a documentação completa em [docs/arquitetura.md](docs/arquitetura.md) e as regras em [.agents/rules/carga.md](.agents/rules/carga.md).

## Estrutura do Monorepo

- `api/` — Backend FastAPI + APScheduler (Python 3.12), repositório PostgreSQL, webhook Evolution e workers (`Dockerfile`, `.env.example`, `requirements.txt`).
- `domain/` — Núcleo de domínio Python puro (entidades, estoque derivado, matching, calculadora de Radar e viagem).
- `shared/test_vectors/` — Vetores de teste JSON determinísticos compartilhados entre Python e Dart.
- `infra/postgres/` — Schema SQL do PostgreSQL 16 (`schema.sql`) para uso local/VPS e portabilidade para Supabase.
- `infra/evolution/` — Configuração da Evolution API v2 (`.env.example`, guias de instância e túnel opcional).
- `functions/` — Appwrite Functions legadas/referência (`webhook`, `processar`, `resumo_noturno`) e clientes compartilhados (`functions/common/`).
- `tests/` — Suítes de testes (`tests/domain/`, `tests/api/`, `tests/functions/`).
- `scripts/` — Utilitários locais e de deploy (`seed_local.py`, `empacotar_functions.py`).
- `docker-compose.yml` — Compose unificado na raiz (`postgres`, `redis`, `evolution-api`, `carga-api` e `cloudflared` opcional com `--profile tunnel`).

## Subida Local (Docker Compose + Seed)

1. Configure os arquivos `.env` a partir dos exemplos (`infra/evolution/.env` e `api/.env`):

```bash
cp infra/evolution/.env.example infra/evolution/.env
cp api/.env.example api/.env
```

2. Suba todos os serviços na raiz do repositório:

```bash
docker compose up -d --build
docker compose ps
```

*(Opcional, caso precise expor a Evolution API externamente: `docker compose --profile tunnel up -d`.)*

3. Inicialize o banco `carga`, aplique `infra/postgres/schema.sql` e crie os dados iniciais idempotentes (viagem aberta + parceiros de teste):

**Linux / macOS:**

```bash
.venv/bin/python scripts/seed_local.py
```

**Windows (PowerShell):**

```powershell
.venv\Scripts\python scripts\seed_local.py
```

Verifique a saúde da API em `http://127.0.0.1:8000/health`.

## Desenvolvimento e Testes

**Linux / macOS:**

```bash
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r requirements-dev.txt
.venv/bin/python -m pytest
```

**Windows (PowerShell):**

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python -m pytest
```
