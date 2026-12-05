# Arquitetura — Sistema "Carga"

Controle de viagens, compras, vendas, perdas, fiado e simulação de margem com zero digitação.

## 1. Stack e Infraestrutura

| Camada | Escolha | Observações |
|---|---|---|
| Canal (MVP) | **Evolution API** (WhatsApp) | Arquitetura **Local-First / VPS Portável** via `docker-compose.yml` unificado na raiz com disco persistente. Usar **chip dedicado**, nunca o número pessoal do usuário. Cloudflare Tunnel (`--profile tunnel`) é opcional e dispensado no fluxo local/VPS. |
| Backend | **FastAPI + APScheduler (Python 3.12)** (`api/`) | Serviço `carga-api` na rede Docker interna (`http://carga-api:8000`), com processamento assíncrono em background e agendamento diário do resumo noturno. |
| Banco de Dados | **PostgreSQL 16** (`infra/postgres/schema.sql`) | Banco dedicado `carga` na instância PostgreSQL local/VPS, com portabilidade direta para VPS Docker ou **Supabase** na Fase 2+. |
| Áudio / Visão / Extração | **Gemini Flash** (API) | Recebe áudio ou imagem direto e devolve JSON estruturado. Nunca faz cálculos financeiros. |
| App | **Flutter / Dart** | Painel de leitura, Radar de Preço e Margem offline, histórico e gestão de fiado. |

## 2. Fluxo de Mensagens (Evolution + FastAPI — Local-First / VPS Portável)

1. Usuário envia áudio, foto ou texto no WhatsApp.
2. Evolution API envia webhook HTTP diretamente pela rede interna Docker para `http://carga-api:8000/webhook` (sem necessidade de túnel no fluxo local/VPS).
3. O endpoint `/webhook` da `carga-api` valida token, whitelist de números (`ALLOWED_NUMBERS`) e idempotência via `message_id`, grava o evento no PostgreSQL e dispara o processamento assíncrono em background (responde `200` rápido).
4. O processamento é **serializado por `owner_id`** para evitar condições de corrida entre mensagens enviadas em sequência rápida (como múltiplos áudios seguidos ou confirmação logo após um lançamento).
5. O worker assíncrono baixa a mídia diretamente via `http://evolution-api:8080` e envia para o Gemini Flash, que **classifica intenções de comando** (confirmação/cancelamento, `desfaz` por último item, número ou termo, consultas `hoje` e `fiado`, e ciclo de viagem por áudio ou texto) e extrai JSON estruturado dos lançamentos, mantendo **zero cálculos no LLM**. Em seguida, o backend normaliza os dados e faz matching aproximado de clientes/fornecedores (`rapidfuzz`).
6. **Modelo otimista com `desfaz`, consultas diretas e confirmação apenas em exceções:**
   - Lançamentos normais são gravados diretamente como `confirmado` no PostgreSQL e respondidos em uma linha via `http://evolution-api:8080` oferecendo `desfaz` (evitando perda silenciosa de áudios na estrada). O comando `desfaz` desfaz o último lançamento ou um lançamento específico do dia por número ou termo (`desfaz 2`, `desfaz diesel`).
   - Confirmação explícita (`pendente` → `sim`) é exigida apenas em exceções determinísticas: parceiro novo ou ambíguo, valor fora do padrão, gasto sem viagem aberta, mudança de produto na viagem e encerramento de viagem.
   - Comandos de consulta direta respondem a partir do PostgreSQL sem passar por cálculos no LLM: `hoje` (lista numerada de lançamentos do dia), `fiado` (saldos em aberto por cliente) e `fiado <nome>` (saldo e histórico de fiado de um cliente).
7. **Ciclo de viagem e transferência de sobra pelo custo:** cada `owner_id` mantém no máximo **1 viagem aberta** por vez (`uq_viagem_owner_aberta`). Uma nova compra abre automaticamente uma viagem se não houver viagem ativa; `viagem.produto` (e `unidade`) é preenchido na 1ª compra da viagem; um gasto sem viagem aberta dispara confirmação perguntando se deve ser lançado em uma viagem ou como gasto geral; o encerramento de viagem exige confirmação explícita. Ao encerrar uma viagem com sobra de estoque e abrir uma nova com **produto compatível**, a sobra pode ser transferida pelo custo usando um par contábil: saída `perda` (`origem='transferencia'`, com `valor_centavos`) na viagem anterior e entrada `compra` (`origem='transferencia'`) na viagem nova — sem contaminar vendas reais nem fiado.
8. O job agendado no `APScheduler` executa o resumo noturno (**20h BRT**) consultando o PostgreSQL e enviando via `http://evolution-api:8080` a consolidação do dia acompanhada da **lista numerada de lançamentos do dia** (compatível com `desfaz <número>`).

## 3. Modelo de Dados (PostgreSQL / Portável Supabase)

Regras estruturais e portabilidade relacional:
- **Valores monetários:** sempre em **centavos (inteiro)** (`int`). Nunca `float`.
- **Quantidades:** sempre inteiros (`int`).
- **Estoque:** derivado em código (`compras - vendas - perdas`), nunca armazenado.
- **Idempotência:** `message_id` usado como chave primária (`id`) em `mensagem`.
- **Multi-tenant:** todas as tabelas possuem `owner_id` / `tenant_id` desde o início.

Tabelas principais (`infra/postgres/schema.sql`):
- `viagem` (`owner_id`, `data`, `origem`, `produto`, `unidade`, `status`: `aberta` | `encerrada`; restrição de 1 viagem aberta por `owner_id` via `uq_viagem_owner_aberta`)
- `parceiro` (`owner_id`, `tipo`: `cliente` | `fornecedor`, `nome`, `nome_normalizado`, `apelidos[]`, `telefone`, `lat`, `lng`)
- `compra` (`owner_id`, `viagem_id`, `parceiro_id`, `quantidade`, `preco_unit_centavos`, `origem`: `'normal' | 'transferencia'`, `status`)
- `gasto` (`owner_id`, `viagem_id`, `categoria`, `valor_centavos`, `comprovante_file_id`, `status`)
- `venda` (`owner_id`, `viagem_id`, `parceiro_id`, `quantidade`, `preco_unit_centavos`, `valor_pago_centavos`, `vencimento`, `status`)
- `pagamento` (`owner_id`, `venda_id`, `parceiro_id` — conta de fiado por cliente, `valor_centavos`, `data`, `origem`: `manual` | `pix`, `status`)
- `perda` (`owner_id`, `viagem_id`, `quantidade`, `motivo`, `origem`: `'normal' | 'transferencia'`, `valor_centavos` — usado em transferências de sobra pelo custo, `status`)
- `lancamento_raw` (`owner_id`, `mensagem_id`, `transcricao`, `json_llm`, `status`, `referencia_ids[]`)
- `mensagem` (`id` = `message_id`, `owner_id`, `recebida_em`)
- `conversa` (`owner_id`, `estado`, `ultimo_lancamento_raw_id`, `atualizado_em`)
- `parametros` (`owner_id`, `preco_venda_esperado_centavos`, `custo_rota_centavos`, `perda_min_bps`, `perda_max_bps`)
- `produto` (`owner_id`, `nome`, `unidade`)

## 4. Motor de Cálculo Determinístico (Radar, Viagem e Fiado)

Implementado em módulo Python puro (`domain/`) e espelhado em Dart (`app/lib/domain/`), validados pelos **mesmos vetores de teste JSON** compartilhados no repositório (`shared/test_vectors/`). Os cálculos de viagem, transferência de sobra e fiado operam em **inteiros puros** com arredondamento determinístico (`div_arred`).

Fórmulas do Radar:
- `investimento = qtd * preco_compra`
- `capital_necessario = investimento + custo_rota`
- `vendaveis(perda) = round(qtd * (1 - perda))` (calculado para faixa `perda_min`, esperada e `perda_max`)
- `venda_estimada = vendaveis * preco_venda`
- `lucro_liquido = venda_estimada - capital_necessario`
- `preco_empate = (venda_estimada - custo_rota) / qtd`

Fórmulas de Viagem, Transferência de Sobra e Fiado (inteiros puros com `div_arred`):
- `custo_medio_unit = div_arred(total_compras, qtd_comprada)`
- `custo_sobra = qtd_sobra * custo_medio_unit`
- `lucro_viagem = total_vendas - total_compras - total_gastos + total_transferencias_saida`
- `saldo_fiado_cliente = max(0, total_vendido - total_pago_na_venda - total_pagamentos)`

Caso de referência: `qtd=3000`, `preco_compra=215` (R$ 2,15), `preco_venda=325` (R$ 3,25), `custo_rota=138000` (R$ 1.380,00), `perda=4%` -> investimento R$ 6.450,00, capital R$ 7.830,00, vendáveis 2.880, venda R$ 9.360,00, lucro R$ 1.530,00, empate ~R$ 2,66.

## 5. Fases de Entrega

- **Fase 1 (MVP):** Estrutura do monorepo, domínio + testes determinísticos, docker-compose local da Evolution, Functions `webhook` e `processar` (áudio/texto -> Gemini -> confirmação -> resumo noturno 20h).
- **Fase 2:** Radar de Preço e Margem (Python + Dart com vetores compartilhados) + App Flutter (painel de leitura + Radar offline + fechar compra).
- **Fase 3:** OCR/Visão de fotos (caderno e comprovantes).
- **Fase 4:** Fiado com cobrança por aprovação de um toque e baixa por Pix.
- **Fase 5+:** Aviso de carga/pré-venda, rota de entrega (OSRM) e multiusuário/SaaS.
