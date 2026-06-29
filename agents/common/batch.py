"""Helpers for the Anthropic Message Batches API.

All non-urgent generation (ad-variant mass production, bulk normalisation,
compliance pre-screens over a backlog) should go through batches: 50% cheaper
on both input and output. Urgent, interactive work uses ClaudeClient.messages.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any

from .models import Tier, model_for

try:
    import anthropic
except Exception:  # pragma: no cover
    anthropic = None  # type: ignore


@dataclass
class BatchRequest:
    custom_id: str
    system: str
    messages: list[dict[str, Any]]
    max_tokens: int = 1024


def submit_batch(tier: Tier, requests: list[BatchRequest]) -> str:
    """Submit a batch, return the batch id. Poll separately for results."""
    if anthropic is None or not os.getenv("ANTHROPIC_API_KEY"):
        raise RuntimeError("Anthropic SDK/key unavailable for batch submission.")
    client = anthropic.Anthropic()
    batch = client.messages.batches.create(
        requests=[
            {
                "custom_id": r.custom_id,
                "params": {
                    "model": model_for(tier),
                    "max_tokens": r.max_tokens,
                    "system": [
                        {
                            "type": "text",
                            "text": r.system,
                            "cache_control": {"type": "ephemeral"},
                        }
                    ],
                    "messages": r.messages,
                },
            }
            for r in requests
        ]
    )
    return batch.id


def fetch_results(batch_id: str) -> Any:  # pragma: no cover - needs live batch
    client = anthropic.Anthropic()
    return client.messages.batches.results(batch_id)
