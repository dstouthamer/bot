"""Google Ads API MCP server.

Wraps the *official* Google Ads API for campaign staging, budget changes and
metric read-back. Reads use GAQL (Google Ads Query Language) against the
GoogleAdsService.search endpoint.

Auth: OAuth2 with a developer token. Required env:
  GOOGLE_ADS_DEVELOPER_TOKEN, GOOGLE_ADS_CLIENT_ID, GOOGLE_ADS_CLIENT_SECRET,
  GOOGLE_ADS_REFRESH_TOKEN, GOOGLE_ADS_CUSTOMER_ID.
A refresh token is exchanged for a short-lived access token at call time.

CRITICAL GUARDRAIL — no auto-spend. `stage_campaign` and `set_budget` NEVER call
Google directly. They return status="requires_approval" + an approval_payload.
The real mutate is gated by guardrails/hitl.py (human-in-the-loop) AND hard
daily/campaign euro ceilings in code. Only `get_metrics` (read) hits the API.
"""
from __future__ import annotations

from mcp.server.fastmcp import FastMCP
from pydantic import BaseModel, Field

from mcp.common.base import audit, env, guarded_post

app = FastMCP("google_ads")

API_BASE = "https://googleads.googleapis.com/v18"
OAUTH_TOKEN_URL = "https://oauth2.googleapis.com/token"


class ApprovalRequest(BaseModel):
    provider: str = "google_ads"
    status: str = "requires_approval"
    action: str
    approval_payload: dict = Field(default_factory=dict)
    note: str = (
        "Spend/launch is gated by guardrails/hitl.py + hard daily/campaign "
        "limits. This tool never mutates live ads."
    )


class Metrics(BaseModel):
    provider: str = "google_ads"
    campaign_id: str
    impressions: int | None = None
    clicks: int | None = None
    cost_eur: float | None = None
    raw: dict = Field(default_factory=dict)


def _customer_id() -> str:
    return env("GOOGLE_ADS_CUSTOMER_ID")  # type: ignore[return-value]


def _access_token() -> str:
    """Exchange the offline refresh token for a short-lived access token."""
    cid = env("GOOGLE_ADS_CLIENT_ID")
    secret = env("GOOGLE_ADS_CLIENT_SECRET")
    refresh = env("GOOGLE_ADS_REFRESH_TOKEN")
    # TODO: real call — POST OAUTH_TOKEN_URL grant_type=refresh_token.
    #   resp = guarded_post(OAUTH_TOKEN_URL, data={...}); return resp.json()["access_token"]
    _ = (cid, secret, refresh, guarded_post, OAUTH_TOKEN_URL)
    raise NotImplementedError("google_ads OAuth2 refresh exchange not yet wired")


@app.tool()
def stage_campaign(spec: dict) -> ApprovalRequest:
    """Stage (do NOT launch) a campaign. Returns an approval request only."""
    audit("google-ads-mcp", "stage_campaign", _customer_id(), spec=spec)
    return ApprovalRequest(
        action="launch_campaign",
        approval_payload={"customer_id": _customer_id(), "spec": spec},
    )


@app.tool()
def set_budget(campaign_id: str, daily_eur: float) -> ApprovalRequest:
    """Request a daily-budget change. Returns an approval request only."""
    audit("google-ads-mcp", "set_budget", campaign_id, daily_eur=daily_eur)
    return ApprovalRequest(
        action="set_budget",
        approval_payload={
            "customer_id": _customer_id(),
            "campaign_id": campaign_id,
            "daily_budget_eur": daily_eur,
        },
    )


@app.tool()
def get_metrics(campaign_id: str) -> Metrics:
    """Read-only metrics via GAQL (GoogleAdsService.search)."""
    audit("google-ads-mcp", "get_metrics", campaign_id)
    headers = {
        "developer-token": env("GOOGLE_ADS_DEVELOPER_TOKEN"),
        "Authorization": f"Bearer {_access_token()}",
    }
    # TODO: real call — POST {API_BASE}/customers/{cid}/googleAds:search with GAQL:
    #   "SELECT campaign.id, metrics.impressions, metrics.clicks, metrics.cost_micros "
    #   f"FROM campaign WHERE campaign.id = {campaign_id}"
    _ = (headers, guarded_post, API_BASE)
    raise NotImplementedError("google_ads get_metrics not yet wired")


if __name__ == "__main__":
    app.run()
