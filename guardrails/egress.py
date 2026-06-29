"""Egress allowlist. MCP servers and agents may only reach approved hosts.

Default-deny. Only official API endpoints are listed — no scraping targets,
no arbitrary URLs. The image/web-fetch tools call check_host() before any
outbound request; a blocked host raises EgressDenied and is audit-logged.
"""
from __future__ import annotations

from urllib.parse import urlparse


class EgressDenied(RuntimeError):
    pass


# Official API hosts only.
ALLOWLIST: set[str] = {
    "api.anthropic.com",
    # marketplaces / suppliers (official APIs)
    "api.bol.com",
    "login.bol.com",
    "sellingpartnerapi-eu.amazon.com",
    "api.aliexpress.com",
    "api.autods.com",
    # feeds / channel managers
    "api.channable.com",
    "api.channelengine.com",
    # marketing APIs
    "graph.facebook.com",
    "googleads.googleapis.com",
    "business-api.tiktok.com",
    # generative media providers (configure to your own deploys)
    "api.openai.com",            # DALL-E / GPT Image
    "generativelanguage.googleapis.com",  # Veo
}


def check_host(url: str) -> str:
    host = (urlparse(url).hostname or "").lower()
    if host not in ALLOWLIST:
        raise EgressDenied(f"host not in egress allowlist: {host!r}")
    return host
