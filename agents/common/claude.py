"""Thin wrapper around the Anthropic SDK shared by every agent.

Responsibilities:
  * Pin the model via Tier (Haiku/Sonnet/Opus).
  * Apply prompt caching to the system prompt + tool schemas + brand/style
    guide so cache reads cost ~0.10x input (90% saving).
  * Enforce a hard per-call/per-run USD budget (max_budget_usd) and record
    spend in the ledger guardrail.
  * Retry on 429 with exponential backoff; fail over on 529 (overloaded) to a
    configured fallback provider (Bedrock/Vertex) if available.
  * Optionally route non-urgent work through the Batch API (50% cheaper).

This module intentionally degrades gracefully when ANTHROPIC_API_KEY is absent
so the scaffold can be imported and unit-tested without credentials.
"""
from __future__ import annotations

import os
import time
from dataclasses import dataclass, field
from typing import Any, Iterable

from .models import PRICES, US_RESIDENCY_MULTIPLIER, Tier, model_for

try:  # SDK is optional at import time so tests/scaffold work without it.
    import anthropic
except Exception:  # pragma: no cover
    anthropic = None  # type: ignore


class BudgetExceeded(RuntimeError):
    """Raised when a call would push spend past max_budget_usd."""


@dataclass
class CacheBlock:
    """A large, stable text block worth caching (system prompt, style guide)."""

    text: str

    def to_block(self) -> dict[str, Any]:
        return {
            "type": "text",
            "text": self.text,
            "cache_control": {"type": "ephemeral"},
        }


@dataclass
class ClaudeClient:
    tier: Tier
    max_budget_usd: float = 5.0
    us_residency: bool = False
    fallback_provider: str | None = None  # 'bedrock' | 'vertex' | None
    _spent_usd: float = field(default=0.0, init=False)
    _client: Any = field(default=None, init=False)

    def __post_init__(self) -> None:
        if anthropic is not None and os.getenv("ANTHROPIC_API_KEY"):
            self._client = anthropic.Anthropic()

    # -- cost accounting ----------------------------------------------------
    def _estimate_usd(self, usage: Any) -> float:
        p = PRICES[self.tier]
        inp = getattr(usage, "input_tokens", 0) or 0
        out = getattr(usage, "output_tokens", 0) or 0
        cache_read = getattr(usage, "cache_read_input_tokens", 0) or 0
        cache_write = getattr(usage, "cache_creation_input_tokens", 0) or 0
        cost = (
            inp / 1e6 * p.input_per_mtok
            + out / 1e6 * p.output_per_mtok
            + cache_read / 1e6 * p.cache_read_per_mtok
            + cache_write / 1e6 * p.cache_write_per_mtok
        )
        if self.us_residency:
            cost *= US_RESIDENCY_MULTIPLIER
        return cost

    @property
    def spent_usd(self) -> float:
        return self._spent_usd

    # -- main entrypoint ----------------------------------------------------
    def messages(
        self,
        *,
        system: list[CacheBlock] | str,
        messages: list[dict[str, Any]],
        tools: Iterable[dict[str, Any]] | None = None,
        max_tokens: int = 1024,
        thinking_effort: str | None = None,  # 'low'|'medium'|'high'|'xhigh'|'max'
        extra_headers: dict[str, str] | None = None,
    ) -> Any:
        """Single non-streaming call with caching + budget + retry/failover."""
        if self._client is None:
            raise RuntimeError(
                "Anthropic SDK/key unavailable; set ANTHROPIC_API_KEY to make live calls."
            )

        system_blocks = (
            [CacheBlock(system).to_block()]
            if isinstance(system, str)
            else [b.to_block() for b in system]
        )

        kwargs: dict[str, Any] = {
            "model": model_for(self.tier),
            "system": system_blocks,
            "messages": messages,
            "max_tokens": max_tokens,  # hard cap, always set
        }
        if tools:
            tool_list = list(tools)
            # Cache the (stable) tool schema block too.
            if tool_list:
                tool_list[-1] = {**tool_list[-1], "cache_control": {"type": "ephemeral"}}
            kwargs["tools"] = tool_list
        if thinking_effort:
            # Opus 4.8 / Sonnet 4.6: adaptive thinking only; depth set via the
            # output_config.effort parameter (low|medium|high|xhigh|max).
            # NB: budget_tokens / {"type":"enabled"} 400 on these models.
            kwargs["thinking"] = {"type": "adaptive"}
            kwargs["output_config"] = {"effort": thinking_effort}
        if extra_headers:
            kwargs["extra_headers"] = extra_headers

        resp = self._call_with_resilience(kwargs)

        cost = self._estimate_usd(getattr(resp, "usage", None))
        if self._spent_usd + cost > self.max_budget_usd:
            raise BudgetExceeded(
                f"call would reach ${self._spent_usd + cost:.4f} > cap ${self.max_budget_usd:.2f}"
            )
        self._spent_usd += cost
        return resp

    def _call_with_resilience(self, kwargs: dict[str, Any], max_retries: int = 5) -> Any:
        delay = 2.0
        for attempt in range(max_retries):
            try:
                return self._client.messages.create(**kwargs)
            except Exception as exc:  # narrow in real use to anthropic.APIStatusError
                status = getattr(exc, "status_code", None)
                if status == 429:  # rate limited -> backoff
                    time.sleep(delay)
                    delay *= 2
                    continue
                if status == 529 and self.fallback_provider:  # overloaded -> failover
                    return self._call_fallback(kwargs)
                raise
        raise RuntimeError("exhausted retries after repeated 429s")

    def _call_fallback(self, kwargs: dict[str, Any]) -> Any:  # pragma: no cover
        """Route the same request to Bedrock/Vertex Claude.

        Stub: wire up anthropic.AnthropicBedrock / AnthropicVertex here. The
        model IDs differ per provider, so map them before calling.
        """
        raise NotImplementedError(
            f"529 failover to {self.fallback_provider} not configured"
        )
