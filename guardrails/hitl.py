"""Human-in-the-loop gate for irreversible / spend-changing actions.

HARD RULE: no advertising-budget change and no campaign launch happens without
an explicit human approval recorded in hitl_approvals. Agents create a pending
request and STOP; a human (via n8n UI / Slack / the portal) approves; only then
does the publication/fulfilment agent proceed. Day- and campaign-level limits
are additionally enforced in code regardless of approval.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

# Hard ceilings enforced in code even after human approval.
MAX_DAILY_BUDGET_EUR = 250.0
MAX_CAMPAIGN_BUDGET_EUR = 2000.0


class ApprovalRequired(RuntimeError):
    """Signals the orchestrator to pause this branch pending human approval."""

    def __init__(self, approval_id: str):
        super().__init__(f"awaiting human approval: {approval_id}")
        self.approval_id = approval_id


class LimitExceeded(RuntimeError):
    pass


@dataclass
class HitlGate:
    db: Any

    def enforce_hard_limits(self, daily_eur: float, campaign_eur: float) -> None:
        if daily_eur > MAX_DAILY_BUDGET_EUR:
            raise LimitExceeded(f"daily {daily_eur} > {MAX_DAILY_BUDGET_EUR}")
        if campaign_eur > MAX_CAMPAIGN_BUDGET_EUR:
            raise LimitExceeded(f"campaign {campaign_eur} > {MAX_CAMPAIGN_BUDGET_EUR}")

    def request(self, action: str, payload: dict, requested_by: str) -> str:
        cur = self.db.execute(
            "INSERT INTO hitl_approvals(action, payload, requested_by) "
            "VALUES (%s, %s, %s) RETURNING id",
            (action, json.dumps(payload), requested_by),
        )
        return str(cur.fetchone()[0])

    def is_approved(self, approval_id: str) -> bool:
        cur = self.db.execute(
            "SELECT state FROM hitl_approvals WHERE id=%s", (approval_id,)
        )
        row = cur.fetchone()
        return bool(row) and row[0] == "approved"

    def gate_launch(self, action: str, payload: dict, requested_by: str,
                    daily_eur: float, campaign_eur: float) -> None:
        """Call before any launch/budget change. Raises until approved."""
        self.enforce_hard_limits(daily_eur, campaign_eur)
        approval_id = self.request(action, payload, requested_by)
        if not self.is_approved(approval_id):
            raise ApprovalRequired(approval_id)
