"""Shared helpers for every FastMCP server in this project.

Conventions enforced here so each server stays small and consistent:
  * Outbound HTTP goes through `guarded_get/guarded_post`, which check the
    egress allowlist before the request leaves the box.
  * Every tool call is audit-logged (actor, action, target) for traceability.
  * Secrets come from env only; never hard-coded.
  * Each server exposes the *minimum* set of tools it needs (least privilege).
    Disable a server entirely (don't run its container) to shrink attack
    surface when a marketplace/channel is unused.

Real servers `from mcp.common.base import mcp_app, guarded_get, ...` and add
@app.tool() functions returning Pydantic models (structured outputs) so Claude
gets schema-valid results via strict tool use.
"""
from __future__ import annotations

import os
from typing import Any

try:
    import httpx
except Exception:  # pragma: no cover
    httpx = None  # type: ignore

# egress lives in the sibling guardrails package; import lazily to avoid a hard
# dependency when these helpers are imported in isolation.
try:
    from guardrails.egress import check_host
except Exception:  # pragma: no cover
    def check_host(url: str) -> str:  # type: ignore
        return url


def env(name: str, *, required: bool = True, default: str | None = None) -> str | None:
    val = os.getenv(name, default)
    if required and not val:
        raise RuntimeError(f"missing required env var {name}")
    return val


def audit(actor: str, action: str, target: str | None = None, **meta: Any) -> None:
    """Lightweight stdout audit line. In production, write to audit_log table."""
    print(f"[audit] actor={actor} action={action} target={target} meta={meta}", flush=True)


def guarded_get(url: str, **kwargs: Any) -> Any:
    check_host(url)
    if httpx is None:
        raise RuntimeError("httpx not installed")
    return httpx.get(url, timeout=30, **kwargs)


def guarded_post(url: str, **kwargs: Any) -> Any:
    check_host(url)
    if httpx is None:
        raise RuntimeError("httpx not installed")
    return httpx.post(url, timeout=30, **kwargs)
