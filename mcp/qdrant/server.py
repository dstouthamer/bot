"""Qdrant vector-store MCP server.

Backs product similarity search and cold-start prior lookup: product
title+description embeddings (vector(1536) in the products table) are mirrored
into Qdrant so agents can find the nearest neighbours of a new product and
transfer learned bandit priors from similar past products. Connects to
QDRANT_URL with qdrant-client; exposes only the minimal upsert/search/ensure
surface (least privilege).
"""
from __future__ import annotations

from typing import Any

from mcp.server.fastmcp import FastMCP
from pydantic import BaseModel, Field
from qdrant_client import QdrantClient
from qdrant_client.http import models as qmodels

from mcp.common.base import audit, env

app = FastMCP("qdrant")

ACTOR = "mcp.qdrant"


class Point(BaseModel):
    id: str | int
    vector: list[float]
    payload: dict[str, Any] = Field(default_factory=dict)


class UpsertResult(BaseModel):
    collection: str
    upserted: int
    status: str


class Hit(BaseModel):
    id: str | int
    score: float
    payload: dict[str, Any] = Field(default_factory=dict)


class SearchResult(BaseModel):
    collection: str
    hits: list[Hit]


class CollectionResult(BaseModel):
    name: str
    existed: bool
    size: int
    distance: str


def _client() -> QdrantClient:
    return QdrantClient(url=env("QDRANT_URL"))


@app.tool()
def ensure_collection(name: str, size: int, distance: str = "Cosine") -> CollectionResult:
    """Create the collection if missing; no-op (and reports existed=True) otherwise."""
    audit(ACTOR, "ensure_collection", target=name, size=size, distance=distance)
    client = _client()
    existed = client.collection_exists(name)
    if not existed:
        client.create_collection(
            collection_name=name,
            vectors_config=qmodels.VectorParams(
                size=size, distance=qmodels.Distance(distance)
            ),
        )
    return CollectionResult(name=name, existed=existed, size=size, distance=distance)


@app.tool()
def upsert_points(collection: str, points: list[Point]) -> UpsertResult:
    """Upsert embedding points (id, vector, payload) into a collection."""
    audit(ACTOR, "upsert_points", target=collection, count=len(points))
    client = _client()
    result = client.upsert(
        collection_name=collection,
        points=[
            qmodels.PointStruct(id=p.id, vector=p.vector, payload=p.payload)
            for p in points
        ],
    )
    return UpsertResult(
        collection=collection, upserted=len(points), status=str(result.status)
    )


@app.tool()
def search(
    collection: str,
    vector: list[float],
    top_k: int = 10,
    filter: dict[str, Any] | None = None,
) -> SearchResult:
    """Nearest-neighbour search; optional Qdrant filter dict (e.g. by category_id)."""
    audit(ACTOR, "search", target=collection, top_k=top_k)
    client = _client()
    qfilter = qmodels.Filter(**filter) if filter else None
    hits = client.search(
        collection_name=collection,
        query_vector=vector,
        limit=top_k,
        query_filter=qfilter,
        with_payload=True,
    )
    return SearchResult(
        collection=collection,
        hits=[Hit(id=h.id, score=h.score, payload=h.payload or {}) for h in hits],
    )


if __name__ == "__main__":
    app.run()
