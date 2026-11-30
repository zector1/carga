# Arquitetura — Sistema "Carga"

Controle de viagens, compras, vendas, perdas, fiado e simulação de margem com zero digitação.

## 1. Stack e Infraestrutura

| Camada | Escolha | Observações |
|---|---|---|
| Canal (MVP) | **Evolution API** (WhatsApp) | Protótipo: Docker no PC + Cloudflare Tunnel. Produção: VPS pequena com disco persistente e HTTPS. Usar **chip dedicado**, nunca o número pessoal do usuário. |
| Backend / BaaS | **Appwrite Cloud** (Databases, Auth, Storage, Functions) | Runtime Python nas Functions. |
| Áudio / Visão / Extração | **Gemini Flash** (API) | Recebe áudio ou imagem direto e devolve JSON estruturado. Nunca faz cálculos financeiros. |
| App | **Flutter / Dart** | Painel de leitura, Radar de Preço e Margem offline, histórico e gestão de fiado. |

## 2. Fluxo de Mensagens (Evolution + Appwrite)

1. Usuário envia áudio, foto ou texto no WhatsApp.
2. Evolution API envia webhook HTTPS para a Appwrite Function `webhook`.
3. `webhook` valida token, whitelist de números e idempotência via `message_id`, grava o evento e dispara `processar` de forma assíncrona (responde 200 rápido).
4. `processar` baixa a mídia da Evolution, envia para o Gemini Flash extrair JSON estruturado, normaliza e faz matching aproximado de clientes/fornecedores (`rapidfuzz`), grava lançamentos como `pendente` e responde via Evolution (pelo Cloudflare Tunnel no protótipo) pedindo confirmação em uma linha.
5. Usuário confirma ("sim"), corrige ou desfaz ("desfaz"). Só após confirmação o lançamento vira `confirmado`.

## 3. Modelo de Dados (Appwrite Databases)

Sem SQL e sem transações multi-documento:
- **Valores monetários:** sempre em **centavos (inteiro)** (`int`). Nunca `float`.
- **Quantidades:** sempre inteiros (`int`).
- **Estoque:** derivado em código (`compras - vendas - perdas`), nunca armazenado.
- **Idempotência:** `message_id` usado como ID do documento em `mensagem`.
- **Multi-tenant:** todas as coleções possuem `owner_id` / `tenant_id` desde o início.

Coleções principais:
- `viagem` (`owner_id`, `data`, `origem`, `status`: `aberta` | `encerrada`)
- `parceiro` (`owner_id`, `tipo`: `cliente` | `fornecedor`, `nome`, `nome_normalizado`, `apelidos[]`, `telefone`, `lat`, `lng`)
- `compra` (`owner_id`, `viagem_id`, `parceiro_id`, `quantidade`, `preco_unit_centavos`, `status`)
- `gasto` (`owner_id`, `viagem_id`, `categoria`, `valor_centavos`, `comprovante_file_id`, `status`)
- `venda` (`owner_id`, `viagem_id`, `parceiro_id`, `quantidade`, `preco_unit_centavos`, `valor_pago_centavos`, `vencimento`, `status`)
- `pagamento` (`owner_id`, `venda_id`, `valor_centavos`, `data`, `origem`: `manual` | `pix`)
- `perda` (`owner_id`, `viagem_id`, `quantidade`, `motivo`, `status`)
- `lancamento_raw` (`owner_id`, `mensagem_id`, `transcricao`, `json_llm`, `status`, `referencia_ids[]`)
- `mensagem` (ID = `message_id`, `owner_id`, `recebida_em`)
- `conversa` (`owner_id`, `estado`, `ultimo_lancamento_raw_id`, `atualizado_em`)
- `parametros` (`owner_id`, `preco_venda_esperado_centavos`, `custo_rota_centavos`, `perda_min_bps`, `perda_max_bps`)
- `produto` (`owner_id`, `nome`, `unidade`)

## 4. Motor de Cálculo Determinístico (Radar e Viagem)

Implementado em módulo Python puro (`domain/`) e espelhado em Dart (`app/lib/domain/`), validados pelos **mesmos vetores de teste JSON** compartilhados no repositório (`shared/test_vectors/`).

Fórmulas:
- `investimento = qtd * preco_compra`
- `capital_necessario = investimento + custo_rota`
- `vendaveis(perda) = round(qtd * (1 - perda))` (calculado para faixa `perda_min`, esperada e `perda_max`)
- `venda_estimada = vendaveis * preco_venda`
- `lucro_liquido = venda_estimada - capital_necessario`
- `preco_empate = (venda_estimada - custo_rota) / qtd`
- `lucro_viagem = total_vendas - total_compras - total_gastos`

Caso de referência: `qtd=3000`, `preco_compra=215` (R$ 2,15), `preco_venda=325` (R$ 3,25), `custo_rota=138000` (R$ 1.380,00), `perda=4%` -> investimento R$ 6.450,00, capital R$ 7.830,00, vendáveis 2.880, venda R$ 9.360,00, lucro R$ 1.530,00, empate ~R$ 2,66.

## 5. Fases de Entrega

- **Fase 1 (MVP):** Estrutura do monorepo, domínio + testes determinísticos, docker-compose local da Evolution, Functions `webhook` e `processar` (áudio/texto -> Gemini -> confirmação -> resumo noturno 20h).
- **Fase 2:** Radar de Preço e Margem (Python + Dart com vetores compartilhados) + App Flutter (painel de leitura + Radar offline + fechar compra).
- **Fase 3:** OCR/Visão de fotos (caderno e comprovantes).
- **Fase 4:** Fiado com cobrança por aprovação de um toque e baixa por Pix.
- **Fase 5+:** Aviso de carga/pré-venda, rota de entrega (OSRM) e multiusuário/SaaS.
