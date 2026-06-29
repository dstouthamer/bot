# Agents & Claude model assignment

Model IDs are centralised in `agents/common/models.py`:

| Tier | Model ID | Used for |
|------|----------|----------|
| `FAST` | `claude-haiku-4-5-20251001` | extraction, normalisation, dedup, routing, pre-screen |
| `WORK` | `claude-sonnet-4-6` | writing, curation, publication — the workhorse |
| `REASON` | `claude-opus-4-8` | planning, multi-step reasoning over the brain |

Calls go through `agents/common/claude.py::ClaudeClient`, which applies prompt
caching to the system prompt + tool schema + brand/style guide, enforces
`max_budget_usd`, retries 429 with backoff, and fails over on 529. Bulk,
non-urgent generation uses `agents/common/batch.py` (Batch API, 50% cheaper).

Adaptive thinking is requested via `thinking_effort="high"`, which maps to
`thinking={"type":"adaptive"}` + `output_config={"effort":"high"}` (the correct
shape for Opus 4.8 / Sonnet 4.6 — `budget_tokens` would 400).

## The nine agents

| # | Agent (`agents/…`) | Model(s) | Responsibility |
|---|--------------------|----------|----------------|
| 1 | `orchestrator` | **Opus 4.8** (routing may drop to Haiku) | Orchestrator-worker: plan a goal, decompose, dispatch 3–5 subagents each with its own context + budget. Fan out only for valuable parallel work (~15× tokens). |
| 2 | `product_research` | **Opus 4.8** | Legal product discovery via web search/fetch + adaptive thinking, under `max_budget_usd`. Wraps external text untrusted; Haiku injection pre-screen before Opus reasons. Tracks web-search spend ($10/1000). |
| 3 | `top_seller` | **Sonnet 4.6** | Rank best-selling products/categories from official bol/Amazon read APIs + the DB. Structured ranked output. |
| 4 | `product_db` | **Sonnet 4.6** curate + **Haiku 4.5** extract | Haiku extracts/normalises/dedups raw supplier data into schema-valid records (strict tool use + structured outputs); Sonnet is the quality gate. |
| 5 | `creative` | **Sonnet 4.6** | Writes ad copy and *directs* image/video models via `image_gen` (Claude makes no pixels). Mass-produces variants (angle × ad_type × channel) through the Batch API. Brand guide cached. Vision = inspiration only, never copy competitor creatives. |
| 6 | `publish` | **Sonnet 4.6** | Publishes across channels via `channable` + `meta/google/tiktok` MCP. Every launch/budget change → `HitlGate.gate_launch` (human approval + hard limits). |
| 7 | `fulfilment` | **Sonnet 4.6** + **Haiku 4.5** | Routes own-stock vs dropship; Haiku extracts routine status. Dropship order creation is human-gated. |
| 8 | `learning_brain` | **Opus 4.8** + **Haiku** + **Sonnet** | Haiku builds the context vector (Feast); the bandit (`brain/bandit.py`) selects arms; Opus explains wins and proposes new arms; Sonnet writes the variants to test; Opus decides when a category prior is strong enough to transfer to a cold-start product. The bandit math stays in code. |
| 9 | `compliance` | **Sonnet 4.6** (+ **Haiku** pre-screen) | Enforces EU VAT/OSS/IOSS, GPSR, GDPR, ad-policy. Fail-closed: only an explicit `pass` sets `compliance_state='approved'`. |

## Integration targets

- **n8n** — Anthropic Chat node, model selectable per node.
- **LangGraph** — `ChatAnthropic(model="claude-sonnet-4-6")` with prompt-caching middleware.
- **CrewAI** — `LLM(model="anthropic/claude-sonnet-4-6", max_tokens=…)` with `max_rpm`/`max_iter`.
- **Ollama** — optional local fallback for cheap/offline routine tasks.
