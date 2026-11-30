# Appwrite Functions — Sistema Carga

Três Appwrite Functions em runtime `python-3.12`:

1. **`webhook`** (`functions/webhook/entrypoint.py`): recebe `messages.upsert` da Evolution API v2, valida `WEBHOOK_TOKEN` em tempo constante, filtra `fromMe`, grupos (`@g.us`) e whitelist (`ALLOWED_NUMBERS`, com resolução de `@lid` via `remoteJidAlt`/`senderPn`), garante idempotência via coleção `mensagem` (409 -> 200 sem reprocessar) e dispara `processar` de forma assíncrona (`xasync=True`).
2. **`processar`** (`functions/processar/entrypoint.py`): baixa áudio da Evolution API quando necessário, extrai JSON estrito via Gemini Flash (`GEMINI_MODEL`), faz matching de parceiro via `domain.matching`, persiste `lancamento_raw` e documentos com status `pendente`, atualiza `conversa` (`aguardando_confirmacao`) e responde em 1:1 com confirmação em uma linha. Trata `"sim"` -> `confirmado`, `"desfaz"` -> `cancelado` e qualquer outra mensagem -> correção/nova extração.
3. **`resumo_noturno`** (`functions/resumo_noturno/entrypoint.py`): agendada via `appwrite.json` (`0 23 * * *` UTC = 20h Brasília), agrega lançamentos confirmados por viagem aberta/dia via `domain.viagem.resumir_viagem` e envia o resumo por WhatsApp ao dono.

## Configuração

Copie `functions/.env.example` e configure as variáveis de ambiente de cada Function no console da Appwrite (nunca commite segredos).

## Empacotamento para deploy

```powershell
.venv\Scripts\python scripts\empacotar_functions.py
```

O script gera `build/<function>/` contendo `domain/`, `functions/common/`, `functions/<function>/` e `requirements.txt`, pronto para deploy via `appwrite.json`.
