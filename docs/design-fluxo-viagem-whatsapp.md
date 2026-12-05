# RFC / Análise de Design — Fluxo de Viagem no WhatsApp (Sistema "Carga")

> **Status:** Em discussão (nenhuma implementação aplicada ainda).
>
> **Objetivo deste documento:** Consolidar o contexto técnico e operacional do sistema **Carga** e mapear as decisões de design, trade-offs e casos de borda sobre como o usuário deve **criar, gerenciar e encerrar viagens** via WhatsApp, associando gastos operacionais, compras de lotes, vendas e perdas.

---

## 1. Contexto do Sistema

O **Carga** é um assistente operacional para comerciantes/transportadores de carga (ex.: hortifruti / CEASA) controlarem **viagens, compras de lotes, gastos de rota, vendas, perdas, fiado e simulação de margem (Radar)** com **zero digitação via WhatsApp** (áudio e texto), complementado por um **App Flutter** (Fase 2+) para painel de leitura e simulação offline.

### Stack Atual (Fase 1 — Local-First / Portável para VPS ou Supabase)
- **Canal WhatsApp:** Evolution API v2 (Docker Compose, chip dedicado, conversa 1:1 com whitelist `ALLOWED_NUMBERS`).
- **Backend:** FastAPI (Python 3.12) + `BackgroundTasks` + `APScheduler` (resumo noturno às 20h BRT).
- **Banco de Dados:** PostgreSQL 16 (`infra/postgres/schema.sql`) com 12 tabelas multi-tenant (`owner_id` obrigatório e indexado em todas).
- **Extração (LLM):** Gemini Flash (`gemini-3.5-flash-lite`, `temperature=0.0`, `response_schema` Pydantic estrito).
- **Núcleo de Domínio (`domain/`):** Python puro, sem I/O, espelhado futuramente em Dart e validado por vetores JSON compartilhados (`shared/test_vectors/`).

### Invariantes Inegociáveis do Projeto
1. **Zero `float` para dinheiro/taxas:** todos os valores monetários são `BIGINT`/`int` em **centavos** (`R$ 2,15` → `215`); perdas percentuais em **basis points** (`0..10000`); quantidades em `int`.
2. **LLM nunca faz cálculo:** o Gemini apenas extrai fatos estruturados de áudio/texto; toda matemática roda em código determinístico.
3. **Estoque sempre derivado:** não existe coluna/tabela `estoque` no banco; o saldo é sempre `compras - vendas - perdas` (apenas registros `confirmado`).
4. **Idempotência:** cada webhook é deduplicado pelo `message_id` na tabela `mensagem`.
5. **Fórmula atual de resultado da viagem:**
   $$\text{lucro\_viagem} = \text{total\_vendas} - \text{total\_compras} - \text{total\_gastos}$$

### Como Funciona Hoje (Estado Atual)
- **Tabela `viagem`:** `id`, `owner_id`, `data`, `origem`, `status` (`'aberta' | 'encerrada'`), `created_at`, `updated_at`.
- **Tabelas vinculadas por `viagem_id`:** `compra`, `gasto`, `venda`, `perda`.
- **Tabelas auxiliares:** `parceiro` (`cliente | fornecedor`), `pagamento` (ligado a `venda_id`), `produto` (`nome`, `unidade`), `lancamento_raw`, `conversa` (`estado: 'ociosa' | 'aguardando_confirmacao'`, `ultimo_lancamento_raw_id`).
- **Vínculo atual:** ao processar um lançamento, o backend chama `repo.get_viagem_aberta(owner_id)` e preenche `viagem_id` automaticamente. Se não houver viagem aberta, salva com `viagem_id = ""` (sem agrupar por viagem).
- **Lacuna atual:** ainda não existe fluxo no WhatsApp para o usuário **criar** ou **encerrar** uma viagem (nos testes locais, a viagem aberta inicial foi inserida via script de seed).

---

## 2. O Problema / Motivação

Na rotina real de campo:
1. O usuário inicia uma viagem (ex.: sai hoje para buscar carga na roça/CEASA).
2. Ao longo da viagem, ele registra **gastos operacionais da viagem** (gasolina/diesel, alimentação, pedágio, chapa/descarga, hospedagem).
3. Ele também registra a **compra do lote de produtos** (quantidade, preço unitário, fornecedor) — que compõe o capital investido e o estoque daquela viagem.
4. Na volta/distribuição, ele registra **vendas** (à vista ou fiado), **perdas/quebras** e **recebimentos**.
5. Tudo precisa acontecer **pelo WhatsApp** (muitas vezes por áudio enquanto dirige ou descarrega), com o menor número possível de mensagens e sem perder a precisão contábil por viagem.

---

## 3. Decisões de Design a Analisar

### D1. O que acontece se o usuário enviar um gasto ou compra sem nenhuma viagem aberta?

| Opção | Comportamento | Prós | Contras |
|---|---|---|---|
| **A. Bloqueio estrito** | Bot recusa o lançamento e pede para abrir uma viagem primeiro (`"Nenhuma viagem aberta. Mande 'nova viagem <origem>' primeiro"`). | Integridade 100% — nenhum lançamento fica órfão (`viagem_id = ""`). | Alto atrito na estrada: obriga o usuário a repetir o áudio/texto do gasto depois de abrir a viagem. |
| **B. Abertura assistida com rascunho (Recomendada p/ avaliar)** | Bot guarda o lançamento como rascunho na conversa e pergunta: *"Você não tem viagem aberta. Quer abrir uma nova viagem agora? Me diga o destino/origem ou responda `sim` para abrir com a data de hoje."* Ao responder, cria a viagem e já salva o lançamento. | Zero retrabalho (usuário não repete os valores) + mantém 100% dos lançamentos vinculados a uma viagem. | Exige mais um estado/tipo de rascunho na máquina de estados da `conversa`. |
| **C. Abertura implícita automática** | Bot cria automaticamente uma viagem (`origem="Viagem DD/MM"`) e já vincula o lançamento, avisando na resposta (`"Abri a Viagem 05/12 automaticamente..."`). | Atrito zero (1 única mensagem). | Risco de criar viagem indesejada se o usuário só queria lançar uma despesa avulsa ou errou o comando. |
| **D. Híbrida por tipo de lançamento** | `compra`, `gasto` e `perda` disparam abertura assistida (Opção B); `pagamento` (recebimento de fiado) funciona mesmo sem viagem aberta. | Reflete a realidade financeira: recebimento de fiado acontece dias depois da viagem encerrar. | Regras um pouco diferentes conforme o tipo (fácil de implementar, mas precisa ficar claro na UX). |

---

### D2. Cardinalidade: 1 viagem aberta por vez vs. Múltiplas viagens simultâneas

**Caso real crítico:** E se o comerciante ainda tiver **sobra de estoque** da Viagem 1 (ex.: 80 caixas restantes para vender amanhã) ou **fiado em aberto** da Viagem 1, mas já precisa sair na estrada hoje para a Viagem 2 (abastecendo diesel e comprando novo lote)?

| Opção | Comportamento | Prós | Contras |
|---|---|---|---|
| **A. Estritamente 1 viagem aberta por vez** | Ao abrir nova viagem, a anterior precisa ser encerrada (ou o bot pergunta se quer encerrar a anterior). | UX ultra simples no WhatsApp — o bot nunca precisa perguntar *"esse gasto é da viagem 1 ou 2?"*. | Se ainda houver sobra física da Viagem 1 sendo vendida enquanto compra a Viagem 2, mistura estoque ou exige transferir a sobra. |
| **B. 1 viagem ativa + fiado desacoplado da viagem** | Apenas 1 viagem aberta para compras/gastos/vendas, mas `pagamento` (fiado) sempre consulta vendas em aberto por cliente (`parceiro_id`), independente da viagem estar encerrada. | Resolve 90% dos casos reais mantendo UX simples no WhatsApp. | Ainda precisa definir o destino de eventual sobra física de estoque ao encerrar a viagem. |
| **C. Múltiplas viagens abertas com "viagem ativa"** | Permite 2+ viagens abertas e um ponteiro `viagem_ativa_id` na `conversa`, com comando para alternar (`trocar viagem`). | Suporta sobreposição total de operações. | Risco alto de erro operacional no WhatsApp (usuário esquece qual viagem está ativa e lança diesel na viagem errada). |

---

### D3. O que fazer ao encerrar uma viagem?

Quando o usuário comanda o encerramento (`encerrar viagem` / áudio *"fechei a viagem"*):
1. **Relatório de fechamento:** exibir um card consolidado (Compras, Gastos operacionais, Vendas totais, Recebido vs. Fiado em aberto, Perdas, Estoque restante, Lucro líquido e Margem).
2. **Sobra de estoque (`estoque > 0`):** o que o bot deve fazer?
   - **Alternativa 1:** Permitir encerrar mesmo com `estoque > 0`, apenas exibindo um alerta no resumo de fechamento.
   - **Alternativa 2:** Perguntar ao usuário o destino da sobra (*"Ainda constam 40 caixas em estoque. Deseja encerrar assim mesmo, lançar como perda ou transferir para a próxima viagem?"*).
3. **Vendas no fiado (`valor_pago_centavos < total`):**
   - Deixar claro a diferença entre **Lucro da viagem (competência)** vs. **Caixa em mão (recebido)**, e manter a cobrança do fiado ativa mesmo após a viagem mudar para `encerrada`.
4. **Ação de alto impacto:** mesmo que compras não peçam confirmação `sim`, **encerrar viagem** deve pedir confirmação (`sim`/`desfaz`) ou permitir `reabrir viagem`?

---

### D4. Como abrir/gerenciar a viagem no WhatsApp (Comando Fixo vs. Linguagem Natural)

Como o usuário usa muito áudio na estrada, qual a melhor combinação?
- **Comandos determinísticos rápidos (sem custo de LLM):**
  - `nova viagem <origem>` (ex.: `nova viagem Petrolina` ou `nova viagem CEASA`)
  - `encerrar viagem` / `fechar viagem`
  - `viagem` / `resumo` (mostra qual viagem está aberta e os totais)
- **Intenção via Gemini Flash (áudio/texto natural):**
  - Ex.: áudio *"Comecei uma viagem agora pra Juazeiro"* ou *"Encerra a viagem do CEASA"*.
  - Exigiria adicionar novas intenções ao `ExtracaoSchema` (`abrir_viagem`, `encerrar_viagem`) mantendo o LLM apenas como extrator de `tipo` + `origem`.
- **Campos mínimos na abertura da viagem:**
  - Só **`origem` / nome livre** (ex.: `"Petrolina"`, `"CEASA 05/12"`) + `data` automática (hoje em BRT)?
  - Ou vale opcionalmente informar **produto principal** e/ou **custo estimado de rota** (conectando com o Radar da Fase 2)?

---

### D5. Múltiplos Produtos na Mesma Viagem vs. 1 Produto por Viagem

Hoje, no schema (`infra/postgres/schema.sql`), `compra`, `venda` e `perda` armazenam `quantidade` e `preco_unit_centavos`, mas **não armazenam `produto_id` / `produto_nome`** (apesar de o Gemini já extrair `itens[].produto` e existir a tabela `produto`).

- **Se uma viagem tem apenas 1 produto** (ex.: só laranja ou só tomate): `calcular_estoque = compras - vendas - perdas` funciona perfeitamente.
- **Se o usuário comprar 2 produtos na mesma viagem** (ex.: 1.000 caixas de laranja + 500 de limão):
  - Sem `produto` nos lançamentos, somar `1000 + 500 = 1500 un` mistura unidades incompatíveis!
  - **Decisão:** Vale já incluir `produto` (opcional ou obrigatório com padrão) em `compra`, `venda` e `perda` agora, ou assumir 1 produto/unidade por viagem no MVP?

---

### D6. Classificação de Gastos: Gasto da Viagem vs. Custo Fixo / Fora de Viagem

- **Gastos diretamente da viagem (`gasto` com `viagem_id`):** combustível/diesel, alimentação, pedágio, chapa/ajudante, hospedagem, gelo/embalagem.
- **Compra do lote (`compra` com `viagem_id`):** mercadoria adquirida de fornecedores (aumenta estoque + entra no capital investido).
- **Dúvida de design:** E despesas que não pertencem a uma única viagem (ex.: troca de pneu, seguro, IPVA, manutenção do caminhão)?
  - **Opção A:** No MVP, tudo entra em `gasto` (se houver viagem aberta entra nela; se não houver, fica como gasto geral mensal com `viagem_id = NULL`).
  - **Opção B:** Ter uma flag/escopo (`viagem` vs `geral`) ou categoria de custo fixo separada para não distorcer o lucro de uma única viagem.

---

### D7. Fluxo de Confirmação vs. Agilidade (`sim` vs. Auto-registro + `desfaz`)

Atualmente o bot está operando em modo misto:
- `compra`: registra direto como `confirmado` e mostra opção `` `desfaz` ``.
- `venda`, `gasto`, `perda`, `pagamento`: nascem `pendente` e pedem `sim` ou `desfaz`.

**Pergunta de design:** Qual deve ser o padrão coerente para toda a experiência do WhatsApp?
- **Modelo 1 (Otimista com `desfaz`):** `compra`, `gasto` e `perda` registram direto como `confirmado` com mensagem rica + botão/comando `desfaz`; apenas operações críticas (`venda` fiado, `encerrar viagem`, cadastro de novo parceiro) pedem confirmação `sim`.
- **Modelo 2 (Tudo otimista + `desfaz`):** todos os lançamentos confirmam direto quando não há ambiguidade/erro, reduzindo pela metade o número de mensagens no WhatsApp, deixando confirmação apenas para ambiguidade de parceiro ou `encerrar viagem`.
- **Modelo 3 (Confirmação explícita padrão):** manter `pendente` → `sim` em tudo (mais seguro para transcrição de áudio com ruído de estrada, porém mais lento).

---

## 4. Perguntas Prontas para Debater com Outras IAs

Se quiser colar este documento para outras IAs criticarem ou proporem um design final, estas perguntas direcionam bem a discussão:

1. *Para um motorista/comerciante usando WhatsApp com áudio na estrada, qual a melhor combinação entre **D1 (sem viagem aberta)** e **D2 (1 viagem aberta vs. múltiplas)** para ter atrito mínimo sem bagunçar estoque e lucro?*
2. *Como lidar de forma simples no WhatsApp com **sobra de estoque** de uma viagem anterior quando o usuário inicia uma nova viagem (D2 + D3)?*
3. *Vale evoluir o schema agora para suportar **múltiplos produtos por viagem (D5)** ou manter 1 produto/unidade por viagem no MVP e evoluir depois?*
4. *Qual deve ser a política de confirmação (D7) considerando que o canal principal será **áudio gravado em ambiente ruidoso (estrada/CEASA)**?*
5. *Qual seria o fluxo conversacional ideal (mensagens exatas de ida e volta) para: (a) abrir viagem, (b) lançar diesel/alimentação, (c) lançar compra do lote, (d) consultar status no meio da viagem e (e) encerrar a viagem?*

---

## 5. Impacto Técnico Estimado (Quando a Decisão For Aprovada)

Nenhum arquivo de código foi alterado ainda. Quando fecharmos o design, o impacto provável será em:
- [docs/arquitetura.md](arquitetura.md) e `.agents/rules/carga.md` (atualizar regras oficiais de viagem e confirmação).
- `infra/postgres/schema.sql` e `api/postgres_repo.py` (se houver novos campos em `viagem`, `conversa`, ou `produto` nos lançamentos).
- `domain/` + `shared/test_vectors/` (se mudar cálculo de estoque por produto ou transferência de saldo entre viagens).
- `functions/common/gemini_extractor.py` (se o LLM passar a extrair intenções `abrir_viagem`/`encerrar_viagem`).
- `functions/processar/processor.py` + `tests/functions/test_processar.py` (máquina de estados da viagem e novas mensagens formatadas).
