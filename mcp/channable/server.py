"""Channable / ChannelEngine product-feed MCP server.

Wraps the *official* Channable (and ChannelEngine-compatible) feed API to push a
normalized product feed to one or more marketplace/comparison channels and to
read back feed processing status. No scraping, no unofficial endpoints.

Auth: bearer token in the `Authorization` header, read from env
CHANNABLE_API_TOKEN. The token scopes which company/project the feed lands in.

Feed items pushed here are OUR OWN catalog data (titles, prices, GTINs). Any
status/error text returned by the channel is UNTRUSTED and is only logged, never
executed as instructions.
"""
from __future__ import annotations

from mcp.server.fastmcp import FastMCP
from pydantic import BaseModel, Field

from mcp.common.base import audit, env, guarded_get, guarded_post

app = FastMCP("channable")

API_BASE = "https://api.channable.com/v1"


class PushResult(BaseModel):
    provider: str = "channable"
    channel: str
    feed_id: str | None = None
    accepted: int = 0
    status: str = "submitted"
    raw: dict = Field(default_factory=dict)


class FeedStatus(BaseModel):
    provider: str = "channable"
    feed_id: str
    state: str = "unknown"  # queued | processing | done | error
    processed: int = 0
    errors: list[str] = Field(default_factory=list)
    raw: dict = Field(default_factory=dict)


class Channel(BaseModel):
    id: str
    name: str
    marketplace: str | None = None
    enabled: bool = True


class ChannelList(BaseModel):
    provider: str = "channable"
    channels: list[Channel] = Field(default_factory=list)


def _auth_headers() -> dict[str, str]:
    token = env("CHANNABLE_API_TOKEN")
    return {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}


@app.tool()
def push_product_feed(channel: str, items: list[dict]) -> PushResult:
    """Push a batch of catalog items to a Channable channel.

    Items are our own product records; the channel validates/normalizes them.
    """
    audit("channable-mcp", "push_product_feed", channel, count=len(items))
    headers = _auth_headers()
    # TODO: real call — POST {API_BASE}/companies/{cid}/feeds with item payload.
    #   resp = guarded_post(f"{API_BASE}/feeds", headers=headers, json={"channel": channel, "items": items})
    #   resp.raise_for_status(); body = resp.json()
    #   return PushResult(channel=channel, feed_id=body["id"], accepted=len(items), raw=body)
    _ = (headers, guarded_post, API_BASE, items)
    raise NotImplementedError("channable push_product_feed not yet wired")


@app.tool()
def get_feed_status(feed_id: str) -> FeedStatus:
    """Read processing status / row-level errors for a previously pushed feed."""
    audit("channable-mcp", "get_feed_status", feed_id)
    headers = _auth_headers()
    # TODO: real call — GET {API_BASE}/feeds/{feed_id}
    _ = (headers, guarded_get, API_BASE)
    raise NotImplementedError("channable get_feed_status not yet wired")


@app.tool()
def list_channels() -> ChannelList:
    """List the channels configured for this Channable project."""
    audit("channable-mcp", "list_channels")
    headers = _auth_headers()
    # TODO: real call — GET {API_BASE}/channels
    _ = (headers, guarded_get, API_BASE)
    raise NotImplementedError("channable list_channels not yet wired")


if __name__ == "__main__":
    app.run()
