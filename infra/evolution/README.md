# Evolution API v2 — Setup Local e Túnel (Sistema Carga)

Infraestrutura Docker Compose para rodar a **Evolution API v2** (`evoapicloud/evolution-api:v2.3.8`) com PostgreSQL, Redis e suporte opcional ao Cloudflare Tunnel (`cloudflared`).

> **AVISO IMPORTANTE — USE CHIP DEDICADO:**
> Utilize **sempre um chip/número dedicado** para conectar na Evolution API. **Nunca utilize o número pessoal do usuário**: além do risco de bloqueio/banimento pelo WhatsApp em automações não oficiais, todas as conversas da conta passam pelo fluxo de webhook.

---

## 1. Pré-requisitos

- **Windows:** [Docker Desktop](https://www.docker.com/products/docker-desktop/) com backend **WSL 2** habilitado e **Docker Compose v2** (`docker compose version`).
- **Linux:** Docker Engine + plugin `docker-compose-plugin`.
- *(Opcional, apenas para Quick Tunnel fora do Docker)* CLI `cloudflared` instalada no host.

---

## 2. Configuração e Validação

1. Entre na pasta `infra/evolution` e crie o arquivo `.env` a partir do exemplo:

   ```bash
   cd infra/evolution
   cp .env.example .env
   ```

2. Edite o `.env` substituindo todos os placeholders (`TROQUE_...`, `SEU_ENDPOINT_WEBHOOK...`):
   - `AUTHENTICATION_API_KEY`: chave forte aleatória para proteger a API.
   - `POSTGRES_PASSWORD` e `DATABASE_CONNECTION_URI`: use a **mesma** senha nos dois campos.
   - `WEBHOOK_GLOBAL_URL`: URL HTTPS da Appwrite Function `webhook` com `?token=<WEBHOOK_TOKEN>`.
   - `TUNNEL_TOKEN`: necessário apenas se for usar Named Tunnel com `--profile tunnel`.

3. Valide a sintaxe do Compose e a interpolação das variáveis antes de subir:

   ```bash
   docker compose config
   ```

   Para validar incluindo o serviço opcional de túnel:

   ```bash
   docker compose --profile tunnel config
   ```

---

## 3. Subir os Containers

Para subir apenas Evolution API + PostgreSQL + Redis (porta exposta **somente** em `127.0.0.1:8080`):

```bash
docker compose up -d
```

Verifique os healthchecks e os logs:

```bash
docker compose ps
docker compose logs -f evolution-api
```

---

## 4. Criar a Instância e Ler o QR Code

Substitua `SUA_CHAVE_API` pelo valor de `AUTHENTICATION_API_KEY` do `.env` e `carga-mvp` pelo nome desejado para a instância:

```bash
curl -X POST "http://127.0.0.1:8080/instance/create" \
  -H "Content-Type: application/json" \
  -H "apikey: SUA_CHAVE_API" \
  -d '{
    "instanceName": "carga-mvp",
    "integration": "WHATSAPP-BAILEYS",
    "qrcode": true
  }'
```

A resposta traz o campo `qrcode.base64` (e `code`). Caso precise gerar/consultar o QR Code novamente ou checar o status da conexão:

```bash
# Reobter QR Code / conectar instância existente
curl -X GET "http://127.0.0.1:8080/instance/connect/carga-mvp" \
  -H "apikey: SUA_CHAVE_API"

# Verificar estado da conexão (esperado: "open" após escanear)
curl -X GET "http://127.0.0.1:8080/instance/connectionState/carga-mvp" \
  -H "apikey: SUA_CHAVE_API"
```

Escaneie o QR Code no WhatsApp do **chip dedicado** (*Aparelhos conectados → Conectar um aparelho*).

---

## 5. Configurar o Webhook

O `.env.example` já habilita o **Webhook Global** (`WEBHOOK_GLOBAL_ENABLED=true`) apontando para a Function `webhook` com `?token=...` e apenas o evento `MESSAGES_UPSERT` ativo (`WEBHOOK_EVENTS_MESSAGES_UPSERT=true`).

Se quiser configurar ou reforçar explicitamente o webhook na instância (garantindo `webhookBase64: false` para manter os webhooks leves):

```bash
curl -X POST "http://127.0.0.1:8080/webhook/set/carga-mvp" \
  -H "Content-Type: application/json" \
  -H "apikey: SUA_CHAVE_API" \
  -d '{
    "enabled": true,
    "url": "https://SEU_ENDPOINT_WEBHOOK.appwrite.global/?token=SEU_WEBHOOK_TOKEN",
    "webhookByEvents": false,
    "webhookBase64": false,
    "events": [
      "MESSAGES_UPSERT"
    ]
  }'
```

> **Por que `webhookBase64: false`?** O `webhook` na Appwrite precisa validar idempotência e responder `200` rápido. Quando há áudio/imagem, a Function `processar` busca a mídia sob demanda na Evolution API via `POST /chat/getBase64FromMediaMessage/{instance}`.

---

## 6. Cloudflare Tunnel (Exposição Segura para o Appwrite Cloud)

### Por que a Function `processar` precisa da URL pública do Tunnel?

O tráfego entre a Evolution API local e o Appwrite Cloud é **bidirecional**:

1. **Evolution (local) → Appwrite `webhook` (nuvem):** a Evolution faz uma requisição HTTPS de saída para o Appwrite. Isso funciona sem túnel.
2. **Appwrite `processar` / `resumo_noturno` (nuvem) → Evolution (local):** as Functions rodam na nuvem do Appwrite e **precisam chamar a Evolution API** para baixar mídias (`/chat/getBase64FromMediaMessage/{instance}`) e enviar mensagens de confirmação ou resumo noturno (`/message/sendText/{instance}`). Como `127.0.0.1:8080` só existe na sua máquina local, o Appwrite Cloud não consegue alcançá-lo sem um túnel HTTPS público.

Por segurança, o `docker-compose.yml` publica a porta `8080` apenas em `127.0.0.1:8080` (nunca exposta diretamente na rede externa).

### Opção A — Quick Tunnel (apenas para teste rápido)

Com os containers rodando localmente, execute no host:

```bash
cloudflared tunnel --url http://localhost:8080
```

O comando exibe uma URL temporária `https://<subdominio-aleatorio>.trycloudflare.com`.
- Configure `EVOLUTION_API_URL` nas variáveis das Appwrite Functions com essa URL.
- **Limitação:** a URL muda toda vez que o processo reinicia; use apenas em testes pontuais.

### Opção B — Named Tunnel com Token (estável para desenvolvimento contínuo)

1. No painel **Cloudflare Zero Trust** (*Networks → Tunnels*), crie um túnel e copie o **Token** gerado.
2. Em *Public Hostname*, aponte o subdomínio desejado (ex.: `evolution.seudominio.com`) para:
   - `http://evolution-api:8080` *(recomendado ao usar o serviço `cloudflared` dentro do Docker Compose, pois ambos compartilham a rede `evolution_net`)*.
3. No `.env`, preencha:
   - `TUNNEL_TOKEN=<seu-token>`
   - `SERVER_URL=https://evolution.seudominio.com`
4. Suba o stack com o profile `tunnel`:

   ```bash
   docker compose --profile tunnel up -d
   ```

5. Atualize `EVOLUTION_API_URL=https://evolution.seudominio.com` nas Appwrite Functions.

---

## 7. Notas de Produção

- **VPS dedicada:** para rodar em produção (fora do PC local), utilize uma VPS pequena (ex.: 2 vCPU, 2–4 GB RAM) com **disco persistente** e backup regular dos volumes nomeados `carga_evolution_postgres_data` e `carga_evolution_instances`.
- **HTTPS obrigatório:** nunca exponha a porta `8080` diretamente na internet sem TLS. Use reverse proxy com HTTPS automático (Caddy, Traefik ou Nginx + Certbot) ou Cloudflare Tunnel, mantendo o bind local em `127.0.0.1:8080` quando aplicável.
- **Tags fixas e segredos:** mantenha versões pinadas no `docker-compose.yml` (evite `:latest`), rotacione `AUTHENTICATION_API_KEY` / `WEBHOOK_TOKEN` e restrinja o acesso à API apenas às Appwrite Functions.
