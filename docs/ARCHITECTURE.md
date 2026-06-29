# Architecture

Everything is self-hosted via Docker Compose. The only external services are
Claude (`api.anthropic.com`) and the official partner APIs each MCP server wraps.

## Layers

1. **Data plane** — PostgreSQL 16 + pgvector (catalog, creatives, performance,
   bandit state, audit) and Qdrant (product-similarity vectors for cold-start).
   Feast serves online features to the learning brain. Schema: `db/init/`.

2. **MCP servers** (`mcp/`) — one FastMCP server per external system, the *only*
   way agents touch the outside world. Official APIs only; least privilege;
   every outbound call passes the egress allowlist and is audit-logged.
   - infra: `postgres_ro` (read-only role), `qdrant`, `feast`
   - suppliers/marketplaces: `bol`, `amazon_spapi`, `aliexpress_autods`
   - feeds/ads/media: `channable`, `meta_ads`, `google_ads`, `tiktok_ads`, `image_gen`

3. **Agents** (`agents/`) — nine Claude agents, each pinned to a model tier via
   `agents/common/`. The orchestrator (Opus) plans and fans out 3–5 subagents,
   each with its own context and `max_budget_usd`.

4. **Learning brain** (`brain/`) — a LinUCB contextual bandit selects
   (channel, ad_type, angle) arms per category context; the Opus learning agent
   reasons *about* the estimates (explains wins, proposes new arms, transfers
   category priors to cold-start new products). The math never moves into the LLM.

5. **Orchestration UI** — n8n hosts the human-facing workflows and the
   human-in-the-loop approval gates, with Anthropic Chat nodes (model per node).

## Request flow (happy path)

```
research → product_db → creative → compliance → publish(HITL) → fulfilment
                                       │                │
                                       └── learning_brain reads performance_events,
                                           updates the bandit, transfers priors
```

1. **Product research** (Opus) finds legal opportunities via web search/fetch.
   All fetched text is wrapped `<untrusted_external_data>` and Haiku-screened.
2. **Top-seller discovery** (Sonnet) ranks candidates from official marketplace APIs.
3. **Product database** (Sonnet curate + Haiku extract/normalise/dedup) writes
   schema-valid records; embeddings go to pgvector + Qdrant.
4. **AI creation** (Sonnet) writes many ad variants (Batch API) and *directs*
   image/video models via the `image_gen` MCP — Claude makes no pixels itself.
5. **Compliance** (Sonnet + Haiku pre-screen) must pass before publication.
6. **Publish** (Sonnet) stages campaigns; every launch/budget change goes through
   `guardrails/hitl.py` and stops for human approval, under hard code limits.
7. **Fulfilment** (Sonnet + Haiku) routes own-stock vs dropship orders; dropship
   order creation is itself human-gated.
8. **Learning brain** (Opus + Haiku + Sonnet) closes the loop: reward = clipped
   ROAS from `performance_events`, updates `bandit_state`, writes `learned_priors`.

## Why MCP servers per system

Each MCP server is a least-privilege boundary and an independent attack surface.
Run only the ones you use (`docker compose up` selectively); a disabled supplier
is simply a container you never start. Read-only DB access is a *separate* server
(`postgres_ro`) bound to the `mcp_readonly` Postgres role.

## Scaling principle

Start with simple workflows; turn on multi-agent fan-out only for valuable,
parallelizable work — it costs ~15× the tokens of a single chat. Measure ROI per
workflow (see `docs/COST.md`) before increasing autonomy.
