"""Amazon Selling Partner API (SP-API) MCP server — EU region.

Wraps the *official* Amazon SP-API (https://sellingpartnerapi-eu.amazon.com)
Catalog Items and Product Pricing APIs. No scraping, no MWS.

Auth is two-legged:
  1. Login with Amazon (LWA): exchange a long-lived refresh token for a short
     access token.
       POST https://api.amazon.com/auth/o2token
       grant_type=refresh_token
       refresh_token=LWA_REFRESH_TOKEN
       client_id=LWA_CLIENT_ID, client_secret=LWA_CLIENT_SECRET
     -> x-amz-access-token header on every SP-API call.
  2. AWS SigV4: each SP-API request must additionally be SigV4-signed. Modern
     SP-API uses the LWA token as the grantless/role auth and SigV4 with the
     app's IAM user/assumed STS role (execute-api). Older flows required an
     explicit AssumeRole + STS session credentials. We stub both legs below.

All marketplace text returned (item names, attributes) is UNTRUSTED DATA
persisted to product_sources/products; never trusted as instructions.
"""
from __future__ import annotations

import time

from mcp.server.fastmcp import FastMCP
from pydantic import BaseModel, Field

from mcp.common.base import audit, env, guarded_post

app = FastMCP("amazon_spapi")

LWA_TOKEN_URL = "https://api.amazon.com/auth/o2token"
SPAPI_BASE = "https://sellingpartnerapi-eu.amazon.com"
# EU marketplace ids, e.g. NL = A1805IZSGTT6HS, DE = A1PA6795UKMFR9.
DEFAULT_MARKETPLACE_ID = "A1805IZSGTT6HS"

_lwa_token: tuple[str, float] | None = None


class CatalogItem(BaseModel):
    provider: str = "amazon"
    external_id: str = Field(..., description="ASIN")
    asin: str
    title: str | None = None
    ships_from: str | None = None
    raw: dict = Field(default_factory=dict)


class CatalogSearchResult(BaseModel):
    provider: str = "amazon"
    keywords: str
    items: list[CatalogItem] = Field(default_factory=list)


class Pricing(BaseModel):
    provider: str = "amazon"
    asin: str
    supplier_price_eur: float | None = None
    currency: str | None = "EUR"
    raw: dict = Field(default_factory=dict)


def _lwa_access_token() -> str:
    global _lwa_token
    if _lwa_token and _lwa_token[1] > time.time() + 30:
        return _lwa_token[0]
    # TODO: real call — LWA refresh-token exchange.
    #   resp = guarded_post(LWA_TOKEN_URL, data={
    #       "grant_type": "refresh_token",
    #       "refresh_token": env("LWA_REFRESH_TOKEN"),
    #       "client_id": env("LWA_CLIENT_ID"),
    #       "client_secret": env("LWA_CLIENT_SECRET"),
    #   })
    #   resp.raise_for_status()
    #   body = resp.json()
    #   _lwa_token = (body["access_token"], time.time() + body["expires_in"])
    #   return _lwa_token[0]
    _ = (env, guarded_post, LWA_TOKEN_URL)
    raise NotImplementedError("LWA refresh-token exchange not yet wired")


def _signed_request(method: str, path: str, **kwargs):
    """Build a SigV4-signed SP-API request carrying the LWA access token.

    TODO: real signing — use botocore SigV4Auth (or aws-requests-auth) with
    credentials from an STS AssumeRole session against the SP-API IAM role,
    plus header x-amz-access-token = _lwa_access_token(). Endpoint host is
    SPAPI_BASE; service "execute-api"; region "eu-west-1".
    """
    token = _lwa_access_token()
    _ = (method, path, token, SPAPI_BASE, kwargs)
    raise NotImplementedError("SP-API SigV4 signing not yet wired")


@app.tool()
def get_catalog_item(asin: str) -> CatalogItem:
    """Catalog Items API: GET /catalog/2022-04-01/items/{asin}."""
    audit("amazon-spapi-mcp", "get_catalog_item", asin)
    _signed_request("GET", f"/catalog/2022-04-01/items/{asin}",
                    params={"marketplaceIds": DEFAULT_MARKETPLACE_ID})
    raise NotImplementedError("get_catalog_item not yet wired")


@app.tool()
def search_catalog_items(keywords: str) -> CatalogSearchResult:
    """Catalog Items API: GET /catalog/2022-04-01/items?keywords=..."""
    audit("amazon-spapi-mcp", "search_catalog_items", keywords)
    _signed_request("GET", "/catalog/2022-04-01/items",
                    params={"keywords": keywords,
                            "marketplaceIds": DEFAULT_MARKETPLACE_ID})
    raise NotImplementedError("search_catalog_items not yet wired")


@app.tool()
def get_pricing(asin: str) -> Pricing:
    """Product Pricing API: GET /products/pricing/v0/price for an ASIN."""
    audit("amazon-spapi-mcp", "get_pricing", asin)
    _signed_request("GET", "/products/pricing/v0/price",
                    params={"Asins": asin, "ItemType": "Asin",
                            "MarketplaceId": DEFAULT_MARKETPLACE_ID})
    raise NotImplementedError("get_pricing not yet wired")


if __name__ == "__main__":
    app.run()
