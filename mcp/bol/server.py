"""bol.com Retailer API MCP server.

Wraps the *official* bol.com Retailer API (https://api.bol.com/retailer) to
look up offers, product content and competing offers by EAN. No scraping.

Auth: OAuth2 client-credentials grant against login.bol.com.
  POST https://login.bol.com/token?grant_type=client_credentials
  with HTTP Basic auth (BOL_CLIENT_ID:BOL_CLIENT_SECRET).
  Returns a bearer token (~5 min TTL) reused across calls until expiry.

Versioning convention: every request MUST send an explicit media type, e.g.
  Accept: application/vnd.retailer.v10+json
  Content-Type: application/vnd.retailer.v10+json
bol pins the API version in the media type rather than the URL path. Bump the
`v10` segment when migrating versions.

Returned marketplace text (titles, descriptions) is UNTRUSTED DATA: it is
persisted into product_sources.raw / products and never executed or trusted as
instructions.
"""
from __future__ import annotations

import base64
import time

from mcp.server.fastmcp import FastMCP
from pydantic import BaseModel, Field

from mcp.common.base import audit, env, guarded_get, guarded_post

app = FastMCP("bol")

TOKEN_URL = "https://login.bol.com/token"
API_BASE = "https://api.bol.com/retailer"
ACCEPT = "application/vnd.retailer.v10+json"

# simple in-process token cache: (access_token, expires_at_epoch)
_token: tuple[str, float] | None = None


class Offer(BaseModel):
    provider: str = "bol"
    external_id: str = Field(..., description="bol offerId or EAN")
    ean: str
    supplier_price_eur: float | None = None
    ships_from: str | None = "NL"
    shipping_days: int | None = None
    raw: dict = Field(default_factory=dict)


class ProductContent(BaseModel):
    provider: str = "bol"
    ean: str
    title: str | None = None
    description: str | None = None
    raw: dict = Field(default_factory=dict)


class CompetingOffers(BaseModel):
    provider: str = "bol"
    ean: str
    offers: list[Offer] = Field(default_factory=list)


def _get_token() -> str:
    global _token
    if _token and _token[1] > time.time() + 30:
        return _token[0]
    cid = env("BOL_CLIENT_ID")
    secret = env("BOL_CLIENT_SECRET")
    basic = base64.b64encode(f"{cid}:{secret}".encode()).decode()
    # TODO: real call — uncomment once allowlist + creds are wired.
    #   resp = guarded_post(
    #       TOKEN_URL,
    #       params={"grant_type": "client_credentials"},
    #       headers={"Authorization": f"Basic {basic}",
    #                "Accept": "application/json"},
    #   )
    #   resp.raise_for_status()
    #   body = resp.json()
    #   _token = (body["access_token"], time.time() + body["expires_in"])
    #   return _token[0]
    _ = (basic, guarded_post, TOKEN_URL)
    raise NotImplementedError("bol OAuth2 client-credentials token exchange not yet wired")


def _auth_headers() -> dict[str, str]:
    return {"Authorization": f"Bearer {_get_token()}", "Accept": ACCEPT}


@app.tool()
def search_offers(ean: str) -> Offer:
    """Look up the retailer's own offer for an EAN (GET /offers, filtered)."""
    audit("bol-mcp", "search_offers", ean)
    headers = _auth_headers()
    # TODO: real call — GET {API_BASE}/offers?ean={ean}
    #   resp = guarded_get(f"{API_BASE}/offers", params={"ean": ean}, headers=headers)
    _ = (headers, guarded_get, API_BASE)
    raise NotImplementedError("bol search_offers not yet wired")


@app.tool()
def get_product_content(ean: str) -> ProductContent:
    """Fetch catalog product content for an EAN (GET /content/products/{ean})."""
    audit("bol-mcp", "get_product_content", ean)
    headers = _auth_headers()
    # TODO: real call — GET {API_BASE}/content/products/{ean}
    _ = (headers, API_BASE)
    raise NotImplementedError("bol get_product_content not yet wired")


@app.tool()
def get_competing_offers(ean: str) -> CompetingOffers:
    """List competing offers on the buy box for an EAN.

    GET /products/{ean}/offers (returns rival prices/conditions).
    """
    audit("bol-mcp", "get_competing_offers", ean)
    headers = _auth_headers()
    # TODO: real call — GET {API_BASE}/products/{ean}/offers
    _ = (headers, API_BASE)
    raise NotImplementedError("bol get_competing_offers not yet wired")


if __name__ == "__main__":
    app.run()
