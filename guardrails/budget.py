"""Hard spend caps backed by the spend_ledger table.

Belt-and-braces with the Anthropic Console caps: the console enforces
per-workspace + monthly limits server-side; this enforces *our* business
limits (per-scope daily caps for ads, web search, model spend) in code so a
runaway agent stops locally before it ever hits the provider.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any


class CapExceeded(RuntimeError):
    pass


# Daily caps in USD per scope. Tune in config / env in production.
DAILY_CAPS_USD: dict[str, float] = {
    "anthropic": 50.0,
    "websearch": 20.0,
    "ads:meta": 100.0,
    "ads:google": 100.0,
    "ads:tiktok": 100.0,
}


@dataclass
class BudgetGuard:
    """Checks a prospective spend against today's ledger total for a scope."""

    db: Any  # a DB-API connection exposing .execute()/.fetchone()

    def spent_today(self, scope: str) -> float:
        cur = self.db.execute(
            "SELECT COALESCE(SUM(amount_usd),0) FROM spend_ledger "
            "WHERE scope=%s AND ts >= date_trunc('day', now())",
            (scope,),
        )
        return float(cur.fetchone()[0])

    def check_and_record(self, scope: str, amount_usd: float, ref: str | None = None) -> None:
        cap = DAILY_CAPS_USD.get(scope)
        if cap is not None and self.spent_today(scope) + amount_usd > cap:
            raise CapExceeded(f"{scope}: would exceed daily cap ${cap:.2f}")
        self.db.execute(
            "INSERT INTO spend_ledger(scope, amount_usd, ref) VALUES (%s,%s,%s)",
            (scope, amount_usd, ref),
        )
