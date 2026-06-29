"""TikTok Marketing API MCP server.

Wraps the *official* TikTok Marketing API
(https://business-api.tiktok.com/open_api) for campaign staging, budget changes
and reporting read-back.

Auth: long-lived access token in env TIKTOK_ACCESS_TOKEN, scoped to the
advertiser in env TIKTOK_ADVERTISER_ID. The token is sent in the
`Access-Token` header per TikTok convention.

CRITICAL GUARDRAIL — no auto-spend. `stage_campaign` and `set_budget` NEVER call
TikTok directly. They return status="requires_approval" + an approval_payload.
The real publish/budget change is gated by guardrails/hitl.py (human-in-the-loop)
AND hard daily/campaign euro ceilings in code. Only `get_reports` (read) hits the
live API.
"""
from __future__ import annotations

from mcp.server.fastmcp import FastMCP
from pydantic import BaseModel, Field

from mcp.common.base import audit, env, guarded_get

app = FastMCP("tiktok_ads")

API_BASE = "https://business-api.tiktok.com/open_api/v1.3"


class ApprovalRequest(BaseModel):
    provider: str = "tiktok"
    status: str = "requires_approval"
    action: str
    approval_payload: dict = Field(default_factory=dict)
    note: str = (
        "Spend/launch is gated by guardrails/hitl.py + hard daily/campaign "
        "limits. This tool never mutates live ads."
    )


class Report(BaseModel):
    provider: str = "tiktok"
    campaign_id: str
    impressions: int | None = None
    clicks: int | None = None
    spend_eur: float | None = None
    raw: dict = Field(default_factory=dict)


def _advertiser() -> str:
    return env("TIKTOK_ADVERTISER_ID")  # type: ignore[return-value]


def _headers() -> dict[str, str]:
    return {"Access-Token": env("TIKTOK_ACCESS_TOKEN"), "Content-Type": "application/json"}


@app.tool()
def stage_campaign(spec: dict) -> ApprovalRequest:
    """Stage (do NOT launch) a campaign. Returns an approval request only."""
    audit("tiktok-ads-mcp", "stage_campaign", _advertiser(), spec=spec)
    return ApprovalRequest(
        action="launch_campaign",
        approval_payload={"advertiser_id": _advertiser(), "spec": spec},
    )


@app.tool()
def set_budget(campaign_id: str, daily_eur: float) -> ApprovalRequest:
    """Request a daily-budget change. Returns an approval request only."""
    audit("tiktok-ads-mcp", "set_budget", campaign_id, daily_eur=daily_eur)
    return ApprovalRequest(
        action="set_budget",
        approval_payload={
            "advertiser_id": _advertiser(),
            "campaign_id": campaign_id,
            "daily_budget_eur": daily_eur,
        },
    )


@app.tool()
def get_reports(campaign_id: str) -> Report:
    """Read-only performance report (GET /report/integrated/get/)."""
    audit("tiktok-ads-mcp", "get_reports", campaign_id)
    headers = _headers()
    # TODO: real call — GET {API_BASE}/report/integrated/get/ with advertiser_id,
    #   report_type=BASIC, dimensions=["campaign_id"], filtered to campaign_id.
    _ = (headers, guarded_get, API_BASE)
    raise NotImplementedError("tiktok get_reports not yet wired")


if __name__ == "__main__":
    app.run()
