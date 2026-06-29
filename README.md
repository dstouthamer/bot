# Multi-agent e-commerce sales & advertising system — Claude as the brain

Een zelf-gehost (Docker Compose) multi-agent systeem dat legaal productonderzoek
doet, een productdatabase beheert, verkoopt via eigen voorraad én dropshipping
(NL + internationaal), met AI veel advertentievarianten genereert, over meerdere
kanalen publiceert, en een **lerend brein** heeft (contextual bandits + Feast +
vector-DB) dat leert welke kanalen/advertentietypes per productcategorie het
best werken en dat toepast op nieuwe producten. Alle AI-redenering loopt via
Anthropic's Claude.

> **Status — runnable scaffold.** The data plane (Postgres+pgvector, Qdrant),
> the **learning brain** (LinUCB contextual bandit, unit-tested), the shared
> Claude layer (model tiering, prompt caching, budget guard, 429/529 handling)
> and all guardrails are real and importable. The partner-API MCP servers
> (bol, Amazon SP-API, AliExpress/AutoDS, Channable, Meta/Google/TikTok, media
> generation) carry official-API auth skeletons and **raise
> `NotImplementedError` where a live credentialed call belongs** — they never
> fabricate data. Add credentials in `.env` to light each one up.

## Architecture at a glance

```
        ┌──────────────┐   plans / dispatches  ┌────────────────────────────┐
        │ Orchestrator │ ───────────────────►  │ 8 specialist Claude agents │
        │  (Opus 4.8)  │ ◄───────────────────  │  (Opus / Sonnet / Haiku)   │
        └──────┬───────┘       results         └─────────────┬──────────────┘
               │                                              │ MCP (FastMCP)
               ▼                                              ▼
        n8n workflows                            ┌────────────────────────────┐
        (Anthropic Chat nodes +                  │ MCP servers — official APIs │
         human-in-the-loop UI)                   │ bol · SP-API · AliExpress/  │
               │                                 │ AutoDS · Channable · Meta · │
               ▼                                 │ Google · TikTok · image-gen │
        ┌──────────────────────────┐            │ + postgres-ro · qdrant·feast│
        │ Learning brain            │            └─────────────┬──────────────┘
        │ contextual bandit (LinUCB)│                          │
        │ + Feast features          │            ┌─────────────▼──────────────┐
        │ + Qdrant similarity       │ ◄────────► │ Postgres + pgvector · Qdrant│
        └──────────────────────────┘            │ · Feast feature store       │
                                                 └────────────────────────────┘
```

See [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) for the full picture and
[`docs/AGENTS.md`](docs/AGENTS.md) for the per-agent Claude-model assignment.

## Quick start

```bash
cp .env.example .env          # fill in ANTHROPIC_API_KEY (rest optional to start)
make infra                    # postgres+pgvector, qdrant  (schema auto-applies)
make test                     # learning-brain unit tests (no credentials needed)
make up                       # MCP servers + n8n  (http://localhost:5678)
```

The orchestrator runs autonomously only when you opt in: `make agents`.

## What's where

| Path | Purpose |
|------|---------|
| `db/init/` | Postgres schema + seed (the single source of truth) |
| `agents/common/` | Shared Claude layer: model tiers, prompt caching, budget, batch |
| `agents/<name>/` | The nine agents, each pinned to its Claude model |
| `brain/` | LinUCB contextual bandit + persistence + Feast repo |
| `guardrails/` | Budget caps, egress allowlist, injection screen, human-in-the-loop |
| `mcp/<name>/` | One FastMCP server per external system (official APIs only) |
| `docs/` | Architecture, agents, guardrails, compliance, cost |

## The nine agents and their Claude models

| # | Agent | Model(s) | Role |
|---|-------|----------|------|
| 1 | Orchestrator | **Opus 4.8** (routing → Haiku) | plan, decompose, dispatch 3–5 subagents |
| 2 | Product research | **Opus 4.8** | legal product discovery, web search/fetch, adaptive thinking |
| 3 | Top-seller discovery | **Sonnet 4.6** | rank best-sellers from official marketplace APIs |
| 4 | Product database | **Sonnet 4.6** + **Haiku 4.5** | curate (Sonnet) + extract/normalise/dedup (Haiku) |
| 5 | AI creation | **Sonnet 4.6** | ad copy + direct image/video models; mass variants via Batch API |
| 6 | Multichannel publish | **Sonnet 4.6** | publish across channels (HITL before launch) |
| 7 | Fulfilment | **Sonnet 4.6** + **Haiku 4.5** | own-stock + dropship orders & status |
| 8 | Learning brain | **Opus 4.8** + **Haiku** + **Sonnet** | reason over bandits/Feast, transfer priors |
| 9 | Compliance | **Sonnet 4.6** (+ **Haiku** pre-screen) | EU VAT/OSS/IOSS, GPSR, GDPR, ad-policy |

Model IDs: Haiku `claude-haiku-4-5-20251001`, Sonnet `claude-sonnet-4-6`, Opus
`claude-opus-4-8`. Centralised in `agents/common/models.py`.

## Principles (non-negotiable)

- **Official APIs only.** No scraping. No copying competitor creatives.
- **Human-in-the-loop** before any ad-budget change or campaign launch, with
  hard daily/campaign limits enforced in code (`guardrails/hitl.py`).
- **Least privilege + egress allowlist** whenever Claude reads external data;
  every untrusted input is screened (Haiku) and structurally separated.
- **Cost discipline:** prompt caching, Batch API, Haiku→Sonnet→Opus tiering,
  hard `max_tokens`, web-search budget tracking. See [`docs/COST.md`](docs/COST.md).
- **Start simple.** Multi-agent fan-out costs ~15× a single chat — use it only
  for valuable, parallelizable work and measure ROI per workflow.

## Legacy

The previous Streamlit OpenAI demo (`streamlit_app.py`) is retained but unrelated
to the agent stack; remove it once you no longer need the reference.
