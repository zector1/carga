# Carga

Sistema de controle de viagens, compras, vendas, perdas, fiado e simulação de margem com zero digitação via WhatsApp.

Consulte a documentação completa em [docs/arquitetura.md](docs/arquitetura.md) e as regras em [.agents/rules/carga.md](.agents/rules/carga.md).

## Estrutura do Monorepo (Fase 1)

- `domain/` — Núcleo de domínio Python puro (entidades, estoque derivado, matching, calculadora de Radar e viagem).
- `shared/test_vectors/` — Vetores de teste JSON determinísticos compartilhados entre Python e Dart.
- `functions/` — Appwrite Functions em Python (`webhook`, `processar`, `resumo_noturno`) e clientes compartilhados (`functions/common/`).
- `infra/evolution/` — Setup local da Evolution API v2 (Docker Compose, `.env.example`, Cloudflare Tunnel).
- `tests/` — Suítes de testes (`tests/domain/`, `tests/functions/`).
- `scripts/` — Utilitários de empacotamento para deploy.

## Desenvolvimento e Testes

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python -m pytest
```
