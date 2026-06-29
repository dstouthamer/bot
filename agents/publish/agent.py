"""Publish agent: stage and launch campaigns across channels.

MODEL ASSIGNMENT
  * Sonnet 4.6 (Tier.WORK) for assembling channel-specific publication payloads
    and final pre-flight checks. Built as ``self.publisher``.

ROLE
  Pushes approved creatives + product feeds live via ``channable`` and the
  per-channel ad MCP tools (meta / google / tiktok).

CRITICAL — HUMAN-IN-THE-LOOP
  Every campaign launch and every budget change MUST pass through
  ``HitlGate.gate_launch`` and raises ``ApprovalRequired`` until a human
  approves. Hard daily/campaign ceilings are enforced in code regardless of
  approval. ``go_live`` refuses to run unless the approval is recorded — there
  is no path to spend without an explicit human sign-off.

Staging produces a schema-valid publication record via STRICT TOOL USE.
"""
from __future__ import annotations

import json
from typing import Any

from agents.common.claude import CacheBlock, ClaudeClient
from agents.common.models import Tier
from guardrails.hitl import ApprovalRequired, HitlGate

SYSTEM_PROMPT = (
    "You assemble channel-ready campaign publications for an e-commerce store. "
    "You map an approved creative + product feed onto a channel's required "
    "fields and run a pre-flight compliance check. You NEVER decide to spend "
    "money — launches and budget changes are gated by a human. Emit the "
    "publication payload by calling the tool with schema-valid arguments."
)

CHANNELS = ["meta", "google", "tiktok"]

# STRICT schema => a valid publications record.
STAGE_TOOL = {
    "name": "emit_publication",
    "description": "Emit one schema-valid, channel-ready publication payload.",
    "strict": True,
    "input_schema": {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "channel": {"type": "string", "enum": CHANNELS},
            "ad_variant_id": {"type": "string"},
            "feed_id": {"type": "string"},
            "headline": {"type": "string"},
            "body": {"type": "string"},
            "cta": {"type": "string"},
            "daily_budget_eur": {"type": "number"},
            "campaign_budget_eur": {"type": "number"},
            "compliance_state": {"type": "string", "enum": ["pending", "passed", "flagged"]},
        },
        "required": [
            "channel", "ad_variant_id", "feed_id", "headline", "body", "cta",
            "daily_budget_eur", "campaign_budget_eur", "compliance_state",
        ],
    },
}

# MCP tools the agent drives (no live client in this scaffold).
TOOLS = [
    "channable.push_product_feed",
    "meta_ads.stage_campaign",
    "google_ads.stage_campaign",
    "tiktok_ads.stage_campaign",
]


class PublishAgent:
    def __init__(self, db: Any, requested_by: str = "publish_agent",
                 max_budget_usd: float = 5.0) -> None:
        self.publisher = ClaudeClient(Tier.WORK, max_budget_usd=max_budget_usd)
        self.gate = HitlGate(db)
        self.requested_by = requested_by

    # -- stage a channel-ready payload (Sonnet, strict output) --------------
    def stage(self, variant: dict[str, Any], channel: str) -> dict[str, Any]:
        """Build a schema-valid publication payload for one channel."""
        resp = self.publisher.messages(
            system=[CacheBlock(SYSTEM_PROMPT)],
            messages=[{
                "role": "user",
                "content": (
                    f"Stage this approved ad_variant for {channel}. Run a "
                    "pre-flight compliance check and set compliance_state. Call "
                    f"emit_publication.\n{json.dumps(variant, sort_keys=True)}"
                ),
            }],
            tools=[STAGE_TOOL],
            max_tokens=1024,
        )
        return self._tool_input(resp, "emit_publication")

    # -- request a launch: ALWAYS through the HITL gate ---------------------
    def request_launch(self, publication: dict[str, Any]) -> str:
        """Gate the launch. Enforces hard limits, then raises until approved.

        Returns the approval_id only if already approved; otherwise the
        ApprovalRequired exception propagates and this branch pauses.
        """
        daily = float(publication["daily_budget_eur"])
        campaign = float(publication["campaign_budget_eur"])
        # Raises LimitExceeded over hard ceilings; ApprovalRequired until signed.
        self.gate.gate_launch(
            action=f"launch_{publication['channel']}",
            payload=publication,
            requested_by=self.requested_by,
            daily_eur=daily,
            campaign_eur=campaign,
        )
        return f"approved:{publication['channel']}"

    # -- go live: only after a recorded human approval ----------------------
    def go_live(self, approval_id: str, publication: dict[str, Any]) -> dict[str, Any]:
        """Push live via channable + the channel MCP. Refuses without approval."""
        if not self.gate.is_approved(approval_id):
            raise ApprovalRequired(approval_id)
        channel = publication["channel"]
        # channable.push_product_feed -> then <channel>_ads.stage_campaign live.
        return {
            "channel": channel,
            "tool": f"{channel}_ads.stage_campaign",
            "feed_tool": "channable.push_product_feed",
            "status": "live",
            "approval_id": approval_id,
        }

    # -- end-to-end control flow --------------------------------------------
    def run(self, variant: dict[str, Any], channel: str) -> dict[str, Any]:
        """Stage -> request launch (HITL) -> go live only after approval."""
        publication = self.stage(variant, channel)
        try:
            approval = self.request_launch(publication)
        except ApprovalRequired as exc:
            # Expected on first pass: a human approves out-of-band, then the
            # orchestrator re-drives go_live with the approval_id.
            return {"status": "awaiting_approval", "approval_id": exc.approval_id}
        approval_id = approval.split(":", 1)[0]
        return self.go_live(approval_id, publication)

    @staticmethod
    def _tool_input(resp: Any, name: str) -> dict[str, Any]:
        for block in getattr(resp, "content", []):
            if getattr(block, "type", None) == "tool_use" and block.name == name:
                return dict(block.input)
        raise ValueError(f"model did not call required tool {name!r}")
