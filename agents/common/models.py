"""Central Claude model registry and tiering.

Single place that names the exact model IDs so every agent stays consistent.
Routing is Haiku -> Sonnet -> Opus: start cheap, escalate only when a task
genuinely needs more capability (the Anthropic scaling principle).
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class Tier(str, Enum):
    FAST = "fast"        # extraction, normalisation, routing, pre-screen
    WORK = "work"        # writing, curation, publication — the workhorse
    REASON = "reason"    # planning, multi-step reasoning over the brain


# Exact model IDs. Keep in sync with docs/AGENTS.md.
MODEL_IDS: dict[Tier, str] = {
    Tier.FAST: "claude-haiku-4-5-20251001",
    Tier.WORK: "claude-sonnet-4-6",
    Tier.REASON: "claude-opus-4-8",
}

# Published list prices (USD per 1M tokens). Used by the budget estimator and
# docs/COST.md. Verify against the Anthropic console before relying on them for
# hard caps — pricing changes.
@dataclass(frozen=True)
class Price:
    input_per_mtok: float
    output_per_mtok: float
    cache_write_per_mtok: float
    cache_read_per_mtok: float  # ~0.10x input = 90% cheaper on cache hits


PRICES: dict[Tier, Price] = {
    Tier.FAST:   Price(1.00, 5.00, 1.25, 0.10),
    Tier.WORK:   Price(3.00, 15.00, 3.75, 0.30),
    Tier.REASON: Price(15.00, 75.00, 18.75, 1.50),
}

# US data-residency adds a 1.1x multiplier — bake it into estimates when the
# workspace is pinned to US residency.
US_RESIDENCY_MULTIPLIER = 1.1

# Web search billed separately: $10 / 1000 searches.
WEB_SEARCH_USD_PER_SEARCH = 10.0 / 1000.0


def model_for(tier: Tier) -> str:
    return MODEL_IDS[tier]
