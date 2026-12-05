# Regras do Projeto — Sistema "Carga"

1. **Fonte da verdade:** Siga sempre `docs/arquitetura.md`.
2. **Dinheiro e quantidades:** Valores monetários são sempre inteiros em **centavos** (`int`). Nunca use `float`/`double` para dinheiro. Quantidades são inteiros.
3. **Cálculo determinístico:** O LLM (Gemini Flash) apenas extrai JSON estruturado de áudio/texto/imagem. Toda matemática financeira, estoque e simulação do Radar roda em código puro, sem I/O.
4. **Paridade Python/Dart:** Qualquer mudança no motor de cálculo deve atualizar os vetores compartilhados em `shared/test_vectors/` e passar nos testes de ambos (`pytest` e `flutter test`).
5. **Estoque derivado:** Nunca armazene saldo de estoque no banco; derive sempre de `compras - vendas - perdas` confirmadas.
6. **Registro otimista + `desfaz` (confirmação em exceções):** Lançamentos normais são registrados diretamente como `confirmado`, com resposta imediata oferecendo `desfaz` (evitando perda silenciosa de áudios na estrada). Confirmação explícita (`pendente` → `sim`) é exigida apenas em exceções determinísticas: parceiro novo ou ambíguo, valor fora do padrão, gasto sem viagem aberta, mudança de produto na viagem e encerramento de viagem.
7. **Idempotência:** Processe webhooks usando `message_id` como chave única para evitar lançamentos duplicados em reenvios da Evolution API.
8. **Segurança e WhatsApp:** Não envie mensagens para terceiros no MVP (apenas conversa 1:1 com o usuário autorizado). Nunca commite segredos, `.env` ou dados reais de clientes.
