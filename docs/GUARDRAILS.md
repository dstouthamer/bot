# Safety guardrails

All guardrails live in `guardrails/` and are wired into the agents and MCP
servers. They are defence-in-depth on top of the Anthropic Console's
per-workspace + monthly spend caps.

## 1. Spend & rate limits (`budget.py`)
- Per-scope **daily USD caps** backed by the `spend_ledger` table
  (`anthropic`, `websearch`, `ads:meta`, …). `BudgetGuard.check_and_record`
  refuses a prospective spend that would exceed the cap, locally, before it
  reaches the provider.
- Per-call/per-run `max_budget_usd` enforced inside `ClaudeClient`
  (`BudgetExceeded`).
- Also set per-workspace spend + rate limits and a monthly cap in the Anthropic
  Console; keep both layers.

## 2. Human-in-the-loop (`hitl.py`)
- **Hard rule:** no ad-budget change and no campaign launch without an explicit
  human approval recorded in `hitl_approvals`. `HitlGate.gate_launch` raises
  `ApprovalRequired` until approved.
- Hard ceilings enforced in code regardless of approval:
  `MAX_DAILY_BUDGET_EUR`, `MAX_CAMPAIGN_BUDGET_EUR`.
- Dropship order creation is gated the same way.
- The ad MCP servers never launch directly — their budget/launch tools return
  `status="requires_approval"` with an approval payload.

## 3. Anti-prompt-injection (`injection_screen.py`)
Applied whenever Claude reads web / marketplace / competitor data:
1. **Haiku pre-screen** (`HAIKU_SCREEN_SYSTEM`) flags injection before the
   content reaches a more capable/expensive agent.
2. **Structural separation** — external text is wrapped
   `<untrusted_external_data source=…>` so it is unambiguously data, not
   instructions.
3. **Heuristic tripwires** for the most common override/exfiltration phrasings.
Combine with least-privilege tool grants and the egress allowlist.

## 4. Egress allowlist (`egress.py`)
Default-deny. MCP servers may only reach approved official-API hosts via
`guarded_get`/`guarded_post`; anything else raises `EgressDenied` and is
audit-logged. No scraping targets, no arbitrary URLs.

## 5. Least privilege & attack surface
- Read-only DB access is a separate MCP server bound to the `mcp_readonly`
  Postgres role (`SELECT` only).
- Each MCP server is an independent surface — run only the ones you use.
- Secrets come from env only; nothing hard-coded.

## 6. Resilience
- 429 → exponential backoff (2s, 4s, 8s, …).
- 529 (overloaded) → optional failover to Bedrock/Vertex Claude
  (`fallback_provider`).

## 7. Audit
Every agent/tool action touching an external system appends to `audit_log`
(actor = agent name + model id, action, target, metadata).
