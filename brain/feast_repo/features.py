"""Feast feature definitions for the contextual-bandit context vector.

These features describe how a product has been performing so the bandit can pick
the best (channel, ad_type, angle) arm. Values are conceptually derived from the
`performance_events` table (impressions/clicks/conversions/revenue/spend) joined
up to the product via publications -> ad_variants. Run `feast apply` then
`feast materialize` against this repo to populate the online store the Feast MCP
server reads.
"""
from __future__ import annotations

from datetime import timedelta

from feast import Entity, FeatureView, Field, PostgreSQLSource
from feast.types import Float32, Int64, String

# The product is the entity the bandit reasons about. join_key matches the
# `product_id` we pass in entity_rows from the Feast MCP server.
product = Entity(
    name="product",
    join_keys=["product_id"],
    description="A catalog product (products.id).",
)

# TODO: create a view/materialised table `product_perf_features` in Postgres that
# rolls performance_events up to one row per product with the columns below and an
# `event_timestamp`. Then this source just reads from it.
product_perf_source = PostgreSQLSource(
    name="product_perf_source",
    # TODO: replace with the real rollup query/table for performance_events.
    query="SELECT product_id, ctr, cvr, roas_7d, category_id, event_timestamp "
    "FROM product_perf_features",
    timestamp_field="event_timestamp",
)

# The context vector the bandit consumes per product.
product_perf_features = FeatureView(
    name="product_perf_features",
    entities=[product],
    ttl=timedelta(days=30),
    schema=[
        Field(name="ctr", dtype=Float32),       # clicks / impressions
        Field(name="cvr", dtype=Float32),       # conversions / clicks
        Field(name="roas_7d", dtype=Float32),   # 7-day return on ad spend
        Field(name="category_id", dtype=Int64), # for category-level priors
    ],
    online=True,
    source=product_perf_source,
    tags={"owner": "brain", "consumes": "performance_events"},
)
