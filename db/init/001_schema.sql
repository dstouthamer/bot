-- =============================================================================
-- Multi-agent e-commerce platform — core schema
-- PostgreSQL 16 + pgvector. This is the single source of truth that every
-- agent and MCP server reads/writes through. The Postgres MCP server exposes
-- a READ-ONLY role over this schema (see mcp/postgres_ro).
-- =============================================================================

CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- ---------------------------------------------------------------------------
-- Catalog
-- ---------------------------------------------------------------------------
CREATE TABLE product_categories (
    id          SERIAL PRIMARY KEY,
    slug        TEXT UNIQUE NOT NULL,
    name        TEXT NOT NULL,
    parent_id   INTEGER REFERENCES product_categories(id),
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- fulfilment_model: 'own_stock' | 'dropship'
CREATE TABLE products (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    sku             TEXT UNIQUE NOT NULL,
    title           TEXT NOT NULL,
    description     TEXT,
    category_id     INTEGER REFERENCES product_categories(id),
    fulfilment_model TEXT NOT NULL DEFAULT 'dropship'
                     CHECK (fulfilment_model IN ('own_stock','dropship')),
    cost_price_eur  NUMERIC(12,2),
    list_price_eur  NUMERIC(12,2),
    stock_qty       INTEGER NOT NULL DEFAULT 0,
    status          TEXT NOT NULL DEFAULT 'draft'
                     CHECK (status IN ('draft','researching','approved','live','retired')),
    -- text-embedding of title+description for similarity / cold-start priors
    embedding       vector(1536),
    attributes      JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_products_category ON products(category_id);
CREATE INDEX idx_products_status   ON products(status);
CREATE INDEX idx_products_embedding ON products USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100);

-- Supplier / source links. ALL data here arrives via official APIs only.
-- provider: 'bol' | 'amazon_spapi' | 'aliexpress' | 'autods' | 'manual'
CREATE TABLE product_sources (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    product_id      UUID NOT NULL REFERENCES products(id) ON DELETE CASCADE,
    provider        TEXT NOT NULL,
    external_id     TEXT NOT NULL,
    supplier_price_eur NUMERIC(12,2),
    shipping_days   INTEGER,
    ships_from      TEXT,             -- country code, e.g. 'NL','CN'
    raw             JSONB NOT NULL DEFAULT '{}'::jsonb,  -- untrusted; treated as data only
    fetched_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (provider, external_id)
);
CREATE INDEX idx_sources_product ON product_sources(product_id);

-- ---------------------------------------------------------------------------
-- Creative / advertising
-- ---------------------------------------------------------------------------
CREATE TABLE channels (
    id          SERIAL PRIMARY KEY,
    slug        TEXT UNIQUE NOT NULL,        -- 'meta','google','tiktok','bol','amazon'
    kind        TEXT NOT NULL,               -- 'marketplace' | 'paid_social' | 'search'
    enabled     BOOLEAN NOT NULL DEFAULT true
);

-- ad_type: 'single_image' | 'carousel' | 'short_video' | 'search_text' ...
CREATE TABLE ad_variants (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    product_id      UUID NOT NULL REFERENCES products(id) ON DELETE CASCADE,
    ad_type         TEXT NOT NULL,
    headline        TEXT,
    body            TEXT,
    cta             TEXT,
    asset_refs      JSONB NOT NULL DEFAULT '[]'::jsonb,  -- URIs to images/video produced by gen models
    angle           TEXT,                                 -- marketing angle / hook label
    generated_by    TEXT,                                 -- 'claude-sonnet-4-6' etc.
    compliance_state TEXT NOT NULL DEFAULT 'pending'
                     CHECK (compliance_state IN ('pending','approved','rejected')),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_variants_product ON ad_variants(product_id);

-- A variant published to a channel = a live "arm" the bandit can pull.
CREATE TABLE publications (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    variant_id      UUID NOT NULL REFERENCES ad_variants(id) ON DELETE CASCADE,
    channel_id      INTEGER NOT NULL REFERENCES channels(id),
    external_ref    TEXT,                 -- campaign/ad id returned by the marketing API
    status          TEXT NOT NULL DEFAULT 'staged'
                     CHECK (status IN ('staged','live','paused','ended')),
    daily_budget_eur NUMERIC(12,2),
    launched_at     TIMESTAMPTZ,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_pub_variant ON publications(variant_id);

-- ---------------------------------------------------------------------------
-- Performance signal (feeds the learning brain + Feast)
-- ---------------------------------------------------------------------------
CREATE TABLE performance_events (
    id              BIGSERIAL PRIMARY KEY,
    publication_id  UUID NOT NULL REFERENCES publications(id) ON DELETE CASCADE,
    ts              TIMESTAMPTZ NOT NULL DEFAULT now(),
    impressions     INTEGER NOT NULL DEFAULT 0,
    clicks          INTEGER NOT NULL DEFAULT 0,
    spend_eur       NUMERIC(12,2) NOT NULL DEFAULT 0,
    conversions     INTEGER NOT NULL DEFAULT 0,
    revenue_eur     NUMERIC(12,2) NOT NULL DEFAULT 0
);
CREATE INDEX idx_perf_pub_ts ON performance_events(publication_id, ts);

-- ---------------------------------------------------------------------------
-- Learning brain: contextual bandit state + transferable priors
-- An "arm" is a (channel, ad_type, angle) combination evaluated within a
-- category context. The math lives in brain/bandit.py; this persists state.
-- ---------------------------------------------------------------------------
CREATE TABLE bandit_arms (
    id          SERIAL PRIMARY KEY,
    channel_id  INTEGER NOT NULL REFERENCES channels(id),
    ad_type     TEXT NOT NULL,
    angle       TEXT NOT NULL DEFAULT 'default',
    UNIQUE (channel_id, ad_type, angle)
);

-- LinUCB / Thompson state, serialized per (category, arm).
CREATE TABLE bandit_state (
    category_id INTEGER NOT NULL REFERENCES product_categories(id),
    arm_id      INTEGER NOT NULL REFERENCES bandit_arms(id),
    a_matrix    JSONB NOT NULL,   -- d x d (LinUCB A)
    b_vector    JSONB NOT NULL,   -- d (LinUCB b)
    pulls       INTEGER NOT NULL DEFAULT 0,
    reward_sum  NUMERIC NOT NULL DEFAULT 0,
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (category_id, arm_id)
);

-- Priors learned per category, transferred to cold-start new products.
CREATE TABLE learned_priors (
    category_id INTEGER NOT NULL REFERENCES product_categories(id),
    arm_id      INTEGER NOT NULL REFERENCES bandit_arms(id),
    prior_mean  NUMERIC NOT NULL,
    prior_var   NUMERIC NOT NULL,
    sample_size INTEGER NOT NULL DEFAULT 0,
    note        TEXT,             -- Claude's natural-language explanation of the win
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (category_id, arm_id)
);

-- ---------------------------------------------------------------------------
-- Compliance, guardrails, audit
-- ---------------------------------------------------------------------------
CREATE TABLE compliance_checks (
    id          UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    subject_type TEXT NOT NULL,   -- 'ad_variant' | 'product' | 'publication'
    subject_id  UUID NOT NULL,
    rule_set    TEXT NOT NULL,    -- 'GPSR','GDPR','EU_VAT_OSS','AD_POLICY'
    verdict     TEXT NOT NULL CHECK (verdict IN ('pass','fail','needs_review')),
    detail      JSONB NOT NULL DEFAULT '{}'::jsonb,
    checked_by  TEXT,             -- model id
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Spend ledger backs the hard budget guardrails (see guardrails/budget.py).
CREATE TABLE spend_ledger (
    id          BIGSERIAL PRIMARY KEY,
    scope       TEXT NOT NULL,    -- 'anthropic' | 'ads:meta' | 'websearch' ...
    amount_usd  NUMERIC(12,4) NOT NULL,
    ref         TEXT,
    ts          TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_spend_scope_ts ON spend_ledger(scope, ts);

-- Human-in-the-loop approvals (budget changes, campaign launches).
CREATE TABLE hitl_approvals (
    id          UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    action      TEXT NOT NULL,
    payload     JSONB NOT NULL,
    state       TEXT NOT NULL DEFAULT 'pending'
                CHECK (state IN ('pending','approved','rejected','expired')),
    requested_by TEXT,
    decided_by  TEXT,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    decided_at  TIMESTAMPTZ
);

-- Append-only audit log for every agent/tool action touching external systems.
CREATE TABLE audit_log (
    id          BIGSERIAL PRIMARY KEY,
    actor       TEXT NOT NULL,    -- agent name + model id
    action      TEXT NOT NULL,
    target      TEXT,
    meta        JSONB NOT NULL DEFAULT '{}'::jsonb,
    ts          TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_audit_ts ON audit_log(ts);

-- ---------------------------------------------------------------------------
-- Read-only role for the Postgres MCP server (least privilege).
-- ---------------------------------------------------------------------------
DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'mcp_readonly') THEN
        CREATE ROLE mcp_readonly LOGIN PASSWORD 'change_me_readonly';
    END IF;
END$$;
GRANT CONNECT ON DATABASE ecommerce TO mcp_readonly;
GRANT USAGE ON SCHEMA public TO mcp_readonly;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO mcp_readonly;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO mcp_readonly;
