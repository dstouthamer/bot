# n8n workflows

`docker compose` mounts this directory read-only into n8n at `/workflows`.
Import the JSON files from the n8n UI (http://localhost:5678 → Workflows →
Import from File), or build your own. n8n stores its own state in Postgres
(`ecommerce` DB), configured in `docker-compose.yml`.

n8n's role here is the **human-facing control plane**:

- **Anthropic Chat nodes** — model selectable per node (Haiku/Sonnet/Opus),
  matching the per-agent assignment in `docs/AGENTS.md`.
- **Human-in-the-loop approvals** — every campaign launch / ad-budget change
  raises a pending row in `hitl_approvals`; an n8n workflow surfaces it for a
  human decision and writes back `approved` / `rejected`. Only then does the
  publish agent proceed (see `guardrails/hitl.py`).
- **Schedulers & webhooks** — trigger non-urgent batch jobs (Batch API), nightly
  performance ingestion into `performance_events`, and the learning-brain update.

## Files

- `hitl_campaign_approval.json` — minimal example: poll `hitl_approvals` for
  `pending` launch requests, post them to a human (Slack/email/UI), and write the
  decision back. Replace the notification node with your own channel.
