# Cost optimisation

Mandatory levers, all implemented in `agents/common/`:

## 1. Prompt caching (`claude.py`)
Cache the stable prefix — system prompt, tool schemas, brand/style guide — with
`cache_control: {type: "ephemeral"}`. Cache reads cost ~0.10× input (≈90%
saving). Caching is a **prefix match**: keep stable content first and volatile
content (timestamps, per-request IDs) last, or the cache silently misses. Verify
with `usage.cache_read_input_tokens`.

## 2. Batch API (`batch.py`)
All non-urgent jobs — mass ad-variant generation, bulk normalisation, backlog
compliance pre-screens — go through the Message Batches API: **50% off input
and output**. Results are unordered; key by `custom_id`.

## 3. Model tiering (Haiku → Sonnet → Opus)
Start cheap, escalate only when needed (`agents/common/models.py`). Published
list prices (USD / 1M tokens):

| Tier | Model | Input | Output |
|------|-------|------:|-------:|
| FAST | Haiku 4.5 | $1.00 | $5.00 |
| WORK | Sonnet 4.6 | $3.00 | $15.00 |
| REASON | Opus 4.8 | $5.00 | $25.00 |

Adaptive thinking (`effort`) is used only where multi-step reasoning is needed
(orchestrator planning, learning-brain explanation) — not on routine extraction.

## 4. Hard `max_tokens`
Always set; never unbounded. `ClaudeClient.messages` requires it (default 1024).

## 5. Watch the extras
- **Web search**: $10 / 1000 searches — tracked and capped
  (`WEB_SEARCH_USD_PER_SEARCH`, `CAP_WEBSEARCH_USD_DAY`).
- **US data residency**: 1.1× multiplier — applied in the cost estimator when
  `ANTHROPIC_US_RESIDENCY=true`.

## 6. Measure ROI before scaling autonomy
Multi-agent fan-out costs ~15× a single chat. The `spend_ledger` table plus the
per-call `ClaudeClient.spent_usd` accounting let you attribute spend per workflow
and per product category. Turn up autonomy only where the measured return
justifies it.
