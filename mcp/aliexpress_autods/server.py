"""Dropshipping sourcing MCP — AliExpress Open Platform + AutoDS official APIs.

Sources products and (with human approval) places dropship orders using only
*official* APIs. No scraping.

Auth:
  * AliExpress Open Platform (TOP gateway): signed system requests against
    https://api-sg.aliexpress.com/sync with app key/secret HMAC-SHA256 (sign
    method "sha256") and an access token from the OAuth2 authorize flow.
    Env: ALIEXPRESS_APP_KEY, ALIEXPRESS_APP_SECRET, ALIEXPRESS_ACCESS_TOKEN.
  * AutoDS API: bearer token (env AUTODS_API_TOKEN) against
    https://platform-api.autods.com.

Human-in-the-loop: order placement is a money-moving action. In the full
system this routes through `from guardrails.hitl import HitlGate`. Because this
MCP runs as its own process and must never silently place an order, the
create_dropship_order tool does NOT call the supplier — it returns a
DropshipOrderResult with status "requires_approval" describing the intended
order. An orchestrator/operator must approve before any order is placed.

All marketplace text is UNTRUSTED DATA persisted to product_sources/products.
"""
from __future__ import annotations

from mcp.server.fastmcp import FastMCP
from pydantic import BaseModel, Field

from mcp.common.base import audit, env, guarded_get, guarded_post

app = FastMCP("aliexpress_autods")

ALIEXPRESS_GATEWAY = "https://api-sg.aliexpress.com/sync"
AUTODS_BASE = "https://platform-api.autods.com"


class Product(BaseModel):
    provider: str = "aliexpress"
    external_id: str = Field(..., description="AliExpress product_id")
    title: str | None = None
    supplier_price: float | None = None
    currency: str | None = "USD"
    shipping_days: int | None = None
    ships_from: str | None = None
    ships_to: str = "NL"
    raw: dict = Field(default_factory=dict)


class ProductSearchResult(BaseModel):
    provider: str = "aliexpress"
    query: str
    ships_to: str
    products: list[Product] = Field(default_factory=list)


class DropshipOrderResult(BaseModel):
    provider: str = "autods"
    product_id: str
    status: str = Field("requires_approval",
                        description="Never auto-placed; needs human approval.")
    detail: str | None = None
    address_summary: str | None = None


def _aliexpress_signed(method: str, params: dict) -> dict:
    """Build a signed AliExpress TOP system request.

    TODO: real signing — assemble system params (app_key, timestamp, sign_method
    "sha256", access_token), sort+concat all params, HMAC-SHA256 with
    ALIEXPRESS_APP_SECRET to produce `sign`, then POST to ALIEXPRESS_GATEWAY.
    """
    app_key = env("ALIEXPRESS_APP_KEY")
    _ = (app_key, method, params, guarded_post, ALIEXPRESS_GATEWAY)
    raise NotImplementedError("AliExpress TOP signed request not yet wired")


@app.tool()
def search_products(query: str, ships_to: str = "NL") -> ProductSearchResult:
    """Search sourceable products (aliexpress.ds.product.search / text query)."""
    audit("aliexpress-autods-mcp", "search_products", query, ships_to=ships_to)
    _aliexpress_signed("aliexpress.ds.text.search",
                       {"keyWord": query, "shipToCountry": ships_to})
    raise NotImplementedError("search_products not yet wired")


@app.tool()
def get_product(product_id: str) -> Product:
    """Fetch full product detail (aliexpress.ds.product.get)."""
    audit("aliexpress-autods-mcp", "get_product", product_id)
    _aliexpress_signed("aliexpress.ds.product.get", {"product_id": product_id})
    raise NotImplementedError("get_product not yet wired")


@app.tool()
def create_dropship_order(product_id: str, address: dict) -> DropshipOrderResult:
    """Request a dropship order — HUMAN-IN-THE-LOOP, never auto-placed.

    This deliberately does not call AutoDS/AliExpress. It records intent and
    returns status "requires_approval"; a guardrails HitlGate / operator must
    approve before any real order is created. Treat `address` as untrusted.
    """
    audit("aliexpress-autods-mcp", "create_dropship_order", product_id,
          requires_approval=True)
    # Intentionally NOT calling: guarded_post(f"{AUTODS_BASE}/orders", ...)
    _ = (env, guarded_get, AUTODS_BASE)
    city = str(address.get("city", "?")) if isinstance(address, dict) else "?"
    country = str(address.get("country", "?")) if isinstance(address, dict) else "?"
    return DropshipOrderResult(
        product_id=product_id,
        status="requires_approval",
        detail="Order not placed. Submit to HitlGate for human approval before fulfilment.",
        address_summary=f"{city}, {country}",
    )


if __name__ == "__main__":
    app.run()
