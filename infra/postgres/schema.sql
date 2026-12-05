-- Schema PostgreSQL idempotente do sistema Carga.
-- Mantém paridade estrita de contratos, tipos e invariantes com appwrite.json e domain/entidades.py.

CREATE TABLE IF NOT EXISTS viagem (
    id TEXT PRIMARY KEY,
    owner_id TEXT NOT NULL,
    data TEXT NOT NULL,
    origem TEXT NOT NULL,
    produto TEXT,
    unidade TEXT,
    status TEXT NOT NULL CHECK (status IN ('aberta', 'encerrada')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_viagem_owner_id ON viagem (owner_id);
CREATE INDEX IF NOT EXISTS idx_viagem_owner_status ON viagem (owner_id, status);
CREATE INDEX IF NOT EXISTS idx_viagem_status ON viagem (status);

CREATE TABLE IF NOT EXISTS parceiro (
    id TEXT PRIMARY KEY,
    owner_id TEXT NOT NULL,
    tipo TEXT NOT NULL CHECK (tipo IN ('cliente', 'fornecedor')),
    nome TEXT NOT NULL,
    nome_normalizado TEXT,
    apelidos TEXT[] NOT NULL DEFAULT '{}',
    telefone TEXT,
    lat DOUBLE PRECISION,
    lng DOUBLE PRECISION,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_parceiro_owner_id ON parceiro (owner_id);
CREATE INDEX IF NOT EXISTS idx_parceiro_owner_tipo ON parceiro (owner_id, tipo);

CREATE TABLE IF NOT EXISTS compra (
    id TEXT PRIMARY KEY,
    owner_id TEXT NOT NULL,
    viagem_id TEXT,
    parceiro_id TEXT,
    quantidade BIGINT NOT NULL CHECK (quantidade >= 0),
    preco_unit_centavos BIGINT NOT NULL CHECK (preco_unit_centavos >= 0),
    origem TEXT NOT NULL DEFAULT 'normal' CHECK (origem IN ('normal', 'transferencia')),
    status TEXT NOT NULL CHECK (status IN ('pendente', 'confirmado', 'cancelado')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_compra_owner_id ON compra (owner_id);
CREATE INDEX IF NOT EXISTS idx_compra_owner_status ON compra (owner_id, status);
CREATE INDEX IF NOT EXISTS idx_compra_owner_viagem_status ON compra (owner_id, viagem_id, status);

CREATE TABLE IF NOT EXISTS gasto (
    id TEXT PRIMARY KEY,
    owner_id TEXT NOT NULL,
    viagem_id TEXT,
    categoria TEXT NOT NULL,
    valor_centavos BIGINT NOT NULL CHECK (valor_centavos >= 0),
    comprovante_file_id TEXT,
    status TEXT NOT NULL CHECK (status IN ('pendente', 'confirmado', 'cancelado')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_gasto_owner_id ON gasto (owner_id);
CREATE INDEX IF NOT EXISTS idx_gasto_owner_status ON gasto (owner_id, status);
CREATE INDEX IF NOT EXISTS idx_gasto_owner_viagem_status ON gasto (owner_id, viagem_id, status);

CREATE TABLE IF NOT EXISTS venda (
    id TEXT PRIMARY KEY,
    owner_id TEXT NOT NULL,
    viagem_id TEXT,
    parceiro_id TEXT,
    quantidade BIGINT NOT NULL CHECK (quantidade >= 0),
    preco_unit_centavos BIGINT NOT NULL CHECK (preco_unit_centavos >= 0),
    valor_pago_centavos BIGINT NOT NULL DEFAULT 0 CHECK (valor_pago_centavos >= 0),
    vencimento TEXT,
    status TEXT NOT NULL CHECK (status IN ('pendente', 'confirmado', 'cancelado')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_venda_owner_id ON venda (owner_id);
CREATE INDEX IF NOT EXISTS idx_venda_owner_status ON venda (owner_id, status);
CREATE INDEX IF NOT EXISTS idx_venda_owner_viagem_status ON venda (owner_id, viagem_id, status);

CREATE TABLE IF NOT EXISTS pagamento (
    id TEXT PRIMARY KEY,
    owner_id TEXT NOT NULL,
    venda_id TEXT,
    parceiro_id TEXT,
    valor_centavos BIGINT NOT NULL CHECK (valor_centavos >= 0),
    data TEXT NOT NULL,
    origem TEXT NOT NULL CHECK (origem IN ('manual', 'pix')),
    status TEXT NOT NULL DEFAULT 'pendente' CHECK (status IN ('pendente', 'confirmado', 'cancelado')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_pagamento_owner_id ON pagamento (owner_id);
CREATE INDEX IF NOT EXISTS idx_pagamento_owner_venda ON pagamento (owner_id, venda_id);
CREATE INDEX IF NOT EXISTS idx_pagamento_owner_status ON pagamento (owner_id, status);

CREATE TABLE IF NOT EXISTS perda (
    id TEXT PRIMARY KEY,
    owner_id TEXT NOT NULL,
    viagem_id TEXT,
    quantidade BIGINT NOT NULL CHECK (quantidade >= 0),
    motivo TEXT,
    origem TEXT NOT NULL DEFAULT 'normal' CHECK (origem IN ('normal', 'transferencia')),
    valor_centavos BIGINT NOT NULL DEFAULT 0 CHECK (valor_centavos >= 0),
    status TEXT NOT NULL CHECK (status IN ('pendente', 'confirmado', 'cancelado')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_perda_owner_id ON perda (owner_id);
CREATE INDEX IF NOT EXISTS idx_perda_owner_status ON perda (owner_id, status);
CREATE INDEX IF NOT EXISTS idx_perda_owner_viagem_status ON perda (owner_id, viagem_id, status);

CREATE TABLE IF NOT EXISTS lancamento_raw (
    id TEXT PRIMARY KEY,
    owner_id TEXT NOT NULL,
    mensagem_id TEXT NOT NULL,
    transcricao TEXT,
    json_llm TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('pendente', 'confirmado', 'cancelado')),
    referencia_ids TEXT[] NOT NULL DEFAULT '{}',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_lancamento_raw_owner_id ON lancamento_raw (owner_id);
CREATE INDEX IF NOT EXISTS idx_lancamento_raw_owner_mensagem ON lancamento_raw (owner_id, mensagem_id);
CREATE INDEX IF NOT EXISTS idx_lancamento_raw_owner_status ON lancamento_raw (owner_id, status);

CREATE TABLE IF NOT EXISTS mensagem (
    id TEXT PRIMARY KEY,
    owner_id TEXT NOT NULL,
    recebida_em TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_mensagem_owner_id ON mensagem (owner_id);

CREATE TABLE IF NOT EXISTS conversa (
    id TEXT PRIMARY KEY,
    owner_id TEXT NOT NULL,
    estado TEXT NOT NULL CHECK (estado IN ('ociosa', 'aguardando_confirmacao')),
    ultimo_lancamento_raw_id TEXT,
    atualizado_em TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_conversa_owner_id ON conversa (owner_id);

CREATE TABLE IF NOT EXISTS parametros (
    id TEXT PRIMARY KEY,
    owner_id TEXT NOT NULL,
    preco_venda_esperado_centavos BIGINT NOT NULL CHECK (preco_venda_esperado_centavos >= 0),
    custo_rota_centavos BIGINT NOT NULL CHECK (custo_rota_centavos >= 0),
    perda_min_bps BIGINT NOT NULL CHECK (perda_min_bps BETWEEN 0 AND 10000),
    perda_max_bps BIGINT NOT NULL CHECK (perda_max_bps BETWEEN 0 AND 10000),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_parametros_owner_id ON parametros (owner_id);

CREATE TABLE IF NOT EXISTS produto (
    id TEXT PRIMARY KEY,
    owner_id TEXT NOT NULL,
    nome TEXT NOT NULL,
    unidade TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_produto_owner_id ON produto (owner_id);

-- Migrações idempotentes para bancos já existentes (executadas antes dos índices dependentes)
ALTER TABLE viagem ADD COLUMN IF NOT EXISTS produto TEXT;
ALTER TABLE viagem ADD COLUMN IF NOT EXISTS unidade TEXT;
ALTER TABLE pagamento ADD COLUMN IF NOT EXISTS parceiro_id TEXT;
ALTER TABLE compra ADD COLUMN IF NOT EXISTS origem TEXT NOT NULL DEFAULT 'normal';
ALTER TABLE perda ADD COLUMN IF NOT EXISTS origem TEXT NOT NULL DEFAULT 'normal';
ALTER TABLE perda ADD COLUMN IF NOT EXISTS valor_centavos BIGINT NOT NULL DEFAULT 0;

CREATE UNIQUE INDEX IF NOT EXISTS uq_viagem_owner_aberta ON viagem (owner_id) WHERE status = 'aberta';
CREATE INDEX IF NOT EXISTS idx_pagamento_owner_parceiro ON pagamento (owner_id, parceiro_id);
