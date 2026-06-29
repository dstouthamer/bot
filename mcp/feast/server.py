"""Feast feature-store MCP server.

Serves the online context vectors that the contextual bandit (brain/bandit.py)
consumes at decision time: per-product performance features (ctr, cvr, roas_7d,
category_id, ...) materialised from performance_events. Wraps a Feast
FeatureStore loaded from the repo at FEAST_REPO (see brain/feast_repo). Exposes a
read-only surface: online feature retrieval and feature-view introspection.
"""
from __future__ import annotations

from typing import Any

from feast import FeatureStore
from mcp.server.fastmcp import FastMCP
from pydantic import BaseModel

from mcp.common.base import audit, env

app = FastMCP("feast")

ACTOR = "mcp.feast"


class OnlineFeatures(BaseModel):
    # column name -> list of values aligned with entity_rows order
    features: dict[str, list[Any]]


class FeatureViewInfo(BaseModel):
    name: str
    entities: list[str]
    features: list[str]


class FeatureViewList(BaseModel):
    feature_views: list[FeatureViewInfo]


def _store() -> FeatureStore:
    # TODO: ensure FEAST_REPO points at brain/feast_repo and that the store has
    # been `feast apply`-ed + materialised so the online store is populated.
    return FeatureStore(repo_path=env("FEAST_REPO"))


@app.tool()
def get_online_features(
    feature_refs: list[str], entity_rows: list[dict]
) -> OnlineFeatures:
    """Fetch online features (e.g. ['product_perf_features:ctr']) for entity rows.

    entity_rows are dicts keyed by entity join key, e.g. [{"product_id": "..."}].
    """
    audit(ACTOR, "get_online_features", refs=feature_refs, n=len(entity_rows))
    store = _store()
    resp = store.get_online_features(
        features=feature_refs, entity_rows=entity_rows
    ).to_dict()
    return OnlineFeatures(features=resp)


@app.tool()
def list_feature_views() -> FeatureViewList:
    """List the feature views registered in the Feast repo with their fields."""
    audit(ACTOR, "list_feature_views")
    store = _store()
    views = []
    for fv in store.list_feature_views():
        views.append(
            FeatureViewInfo(
                name=fv.name,
                entities=list(fv.entities),
                features=[f.name for f in fv.features],
            )
        )
    return FeatureViewList(feature_views=views)


if __name__ == "__main__":
    app.run()
