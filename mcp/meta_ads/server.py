"""Meta Marketing API MCP server (Facebook / Instagram ads).

Wraps the *official* Meta Marketing API (https://graph.facebook.com) for
audience previewing, campaign staging and performance read-back.

Auth: long-lived system-user access token in env META_ACCESS_TOKEN, scoped to
the ad account in env META_AD_ACCOUNT_ID (form `act_<id>`). Tokens are passed as
the `access_token` query/header param per Graph API convention.

CRITICAL GUARDRAIL — no auto-spend. `stage_campaign` and `set_campaign_budget`
NEVER call Meta directly. They return status="requires_approval" plus an
approval_payload. The real publish/budget change is gated by
guardrails/hitl.py (human-in-the-loop) AND hard daily/campaign euro ceilings
enforced in code. Only the read tools (`preview_audience`, `get_insights`) ever
touch the live API.
"""
from __future__ import annotations

from mcp.server.fastmcp import FastMCP
from pydantic import BaseModel, Field

from mcp.common.base import audit, env, guarded_get

app = FastMCP("meta_ads")

GRAPH = "https://graph.facebook.com/v21.0"


class AudiencePreview(BaseModel):
    provider: str = "meta"
    estimated_audience: int | None = None
    spec: dict = Field(default_factory=dict)
    raw: dict = Field(default_factory=dict)


class ApprovalRequest(BaseModel):
    provider: str = "meta"
    status: str = "requires_approval"
    action: str
    approval_payload: dict = Field(default_factory=dict)
    note: str = (
        "Spend/launch is gated by guardrails/hitl.py + hard daily/campaign "
        "limits. This tool never mutates live ads."
    )


class Insights(BaseModel):
    provider: str = "meta"
    campaign_id: str
    impressions: int | None = None
    clicks: int | None = None
    spend_eur: float | None = None
    raw: dict = Field(default_factory=dict)


def _account() -> str:
    return env("META_AD_ACCOUNT_ID")  # type: ignore[return-value]


def _token() -> str:
    return env("META_ACCESS_TOKEN")  # type: ignore[return-value]


@app.tool()
def preview_audience(spec: dict) -> AudiencePreview:
    """Read-only reach estimate for a targeting spec (GET /reachestimate)."""
    audit("meta-ads-mcp", "preview_audience", _account())
    # TODO: real call — GET {GRAPH}/{act_id}/reachestimate?targeting_spec=...
    _ = (guarded_get, GRAPH, _token(), spec)
    raise NotImplementedError("meta preview_audience not yet wired")


@app.tool()
def stage_campaign(spec: dict) -> ApprovalRequest:
    """Stage (do NOT launch) a campaign. Returns an approval request only."""
    audit("meta-ads-mcp", "stage_campaign", _account(), spec=spec)
    return ApprovalRequest(
        action="launch_campaign",
        approval_payload={"ad_account_id": _account(), "spec": spec},
    )


@app.tool()
def set_campaign_budget(campaign_id: str, daily_eur: float) -> ApprovalRequest:
    """Request a daily-budget change. Returns an approval request only."""
    audit("meta-ads-mcp", "set_campaign_budget", campaign_id, daily_eur=daily_eur)
    return ApprovalRequest(
        action="set_campaign_budget",
        approval_payload={
            "ad_account_id": _account(),
            "campaign_id": campaign_id,
            "daily_budget_eur": daily_eur,
        },
    )


@app.tool()
def get_insights(campaign_id: str) -> Insights:
    """Read-only performance pull (GET /{campaign_id}/insights)."""
    audit("meta-ads-mcp", "get_insights", campaign_id)
    # TODO: real call — GET {GRAPH}/{campaign_id}/insights?fields=impressions,clicks,spend
    _ = (guarded_get, GRAPH, _token())
    raise NotImplementedError("meta get_insights not yet wired")


if __name__ == "__main__":
    app.run()
