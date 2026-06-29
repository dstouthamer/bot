"""Creative agent: ad copywriter + media director.

MODEL ASSIGNMENT
  * Sonnet 4.6 (Tier.WORK) for everything here — copywriting and creative
    direction is the workhorse tier. Built as ``self.writer``.

ROLE
  Mass-produces ad variants across the angle x ad_type x channel matrix and
  DIRECTS the image/video models via the ``image_gen`` MCP. Claude makes NO
  pixels — it writes the brief/prompt and the media model renders it. Vision is
  used only to draw inspiration from references, NEVER to copy a competitor's
  creative.

BATCH-FIRST
  Variant generation is non-urgent and bulk, so it goes through the Batch API
  (50% cheaper) via ``submit_batch`` / ``BatchRequest``. The brand & style guide
  is passed as a cached ``CacheBlock`` so the (large, stable) prefix costs
  ~0.10x on every request. Each variant is emitted with STRICT TOOL USE so the
  output is a schema-valid ``ad_variants`` row.
"""
from __future__ import annotations

import json
from itertools import product
from typing import Any

from agents.common.batch import BatchRequest, submit_batch
from agents.common.claude import CacheBlock, ClaudeClient
from agents.common.models import Tier

SYSTEM_PROMPT = (
    "You are a senior e-commerce performance copywriter and creative director. "
    "You write conversion-focused ad copy and you DIRECT image/video models — "
    "you never produce pixels yourself, only the prompt/brief. Stay strictly on "
    "brand. When shown competitor creatives, use them ONLY as inspiration for an "
    "original idea; never reproduce their wording, layout, or imagery. Emit each "
    "variant by calling the tool with schema-valid arguments."
)

# The variant matrix.
ANGLES = ["benefit", "social_proof", "scarcity", "problem_solution"]
AD_TYPES = ["single_image", "carousel", "short_video"]
CHANNELS = ["meta", "google", "tiktok"]

# STRICT schema => a valid ad_variants record every time.
VARIANT_TOOL = {
    "name": "emit_ad_variant",
    "description": "Emit one schema-valid ad_variants record.",
    "strict": True,
    "input_schema": {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "headline": {"type": "string"},
            "body": {"type": "string"},
            "cta": {"type": "string"},
            "angle": {"type": "string", "enum": ANGLES},
            "ad_type": {"type": "string", "enum": AD_TYPES},
            "channel": {"type": "string", "enum": CHANNELS},
            "media_brief": {"type": "string", "description": "Prompt for image_gen — no pixels here."},
        },
        "required": ["headline", "body", "cta", "angle", "ad_type", "channel", "media_brief"],
    },
}

# MCP tools the agent directs (no live client in this scaffold).
TOOLS = ["image_gen.generate_image", "image_gen.generate_video"]


class CreativeAgent:
    def __init__(self, brand_style_guide: str, max_budget_usd: float = 5.0) -> None:
        self.writer = ClaudeClient(Tier.WORK, max_budget_usd=max_budget_usd)
        # Cache the large, stable brand/style guide — it prefixes every call.
        self.style_block = CacheBlock(brand_style_guide)

    # -- bulk variant production via the Batch API --------------------------
    def write_variants(self, product_rec: dict[str, Any], n: int = 1) -> str:
        """Fan out across angle x ad_type x channel and submit a batch.

        Returns the batch id; poll separately for the schema-valid records.
        ``n`` repeats each cell for A/B headroom.
        """
        prod_json = json.dumps(product_rec, sort_keys=True)
        requests: list[BatchRequest] = []
        for angle, ad_type, channel in product(ANGLES, AD_TYPES, CHANNELS):
            for k in range(n):
                requests.append(BatchRequest(
                    custom_id=f"{product_rec.get('ean','x')}-{angle}-{ad_type}-{channel}-{k}",
                    # submit_batch caches this system text; keep the guide first.
                    system=f"{SYSTEM_PROMPT}\n\n# BRAND & STYLE GUIDE\n{self.style_block.text}",
                    messages=[{
                        "role": "user",
                        "content": (
                            f"Write one {ad_type} ad for {channel} using the "
                            f"{angle} angle. Call emit_ad_variant. Product:\n{prod_json}"
                        ),
                    }],
                    max_tokens=1024,
                ))
        return submit_batch(Tier.WORK, requests)

    # -- direct the media model (Claude makes no pixels) --------------------
    def direct_media(self, variant: dict[str, Any]) -> dict[str, Any]:
        """Turn a variant's media_brief into an image_gen MCP call spec."""
        tool = (
            "image_gen.generate_video"
            if variant.get("ad_type") == "short_video"
            else "image_gen.generate_image"
        )
        # The harness invokes this MCP tool; Claude only authored the prompt.
        return {
            "tool": tool,
            "args": {
                "prompt": variant["media_brief"],
                "channel": variant["channel"],
                "aspect_ratio": "9:16" if variant["channel"] == "tiktok" else "1:1",
            },
        }

    # -- end-to-end control flow --------------------------------------------
    def run(self, product_rec: dict[str, Any], n: int = 1) -> dict[str, Any]:
        """Submit the variant batch, then (once fetched) attach media specs.

        In production: submit -> poll fetch_results -> for each schema-valid
        variant call direct_media -> persist ad_variants rows with asset_refs
        and compliance_state='pending'.
        """
        batch_id = self.write_variants(product_rec, n=n)
        # Sketch: results arrive unordered, keyed by custom_id. Each tool_use
        # input is already a schema-valid ad_variants record; pair it with the
        # generated asset_refs from direct_media before publication screens it.
        return {
            "batch_id": batch_id,
            "expected_variants": len(ANGLES) * len(AD_TYPES) * len(CHANNELS) * n,
            "generated_by": "creative",
        }
