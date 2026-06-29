"""Generative-media director MCP server.

Claude itself produces NO pixels and NO video frames. This server is the only
place creative assets are made, and it does so by ORCHESTRATING external
generative-media providers over HTTP. Claude calls these tools with a text brief;
the providers render; this server returns asset URIs as structured Pydantic
output.

Supported providers:
  Images:
    * flux / stable-diffusion — self-hosted inference endpoint, env SD_ENDPOINT.
    * dalle / gpt-image        — OpenAI Images API (https://api.openai.com),
                                 env OPENAI_API_KEY.
  Video:
    * veo — Google Veo via the Gemini API
            (https://generativelanguage.googleapis.com), env GEMINI_API_KEY.

CREATIVE POLICY (load-bearing): prompts describe OUR OWN product and brand for
INSPIRATION ONLY. Never instruct a provider to copy, reproduce, or imitate a
competitor's creative, trademarked character, or copyrighted artwork. Briefs are
generated from our catalog data, not by mimicking scraped competitor assets.
"""
from __future__ import annotations

from mcp.server.fastmcp import FastMCP
from pydantic import BaseModel, Field

from mcp.common.base import audit, env, guarded_post

app = FastMCP("image_gen")

OPENAI_IMAGES_URL = "https://api.openai.com/v1/images/generations"
VEO_BASE = "https://generativelanguage.googleapis.com/v1beta"

IMAGE_PROVIDERS = {"flux", "stable-diffusion", "dalle", "gpt-image"}
SELF_HOSTED = {"flux", "stable-diffusion"}


class ImageAsset(BaseModel):
    provider: str
    prompt: str
    size: str
    asset_uri: str | None = None
    status: str = "generated"
    raw: dict = Field(default_factory=dict)


class VideoAsset(BaseModel):
    provider: str
    prompt: str
    asset_uri: str | None = None
    status: str = "generated"
    raw: dict = Field(default_factory=dict)


@app.tool()
def generate_image(prompt: str, provider: str = "flux", size: str = "1024x1024") -> ImageAsset:
    """Render an original product/brand image. Inspiration only; never copy
    competitor creatives.

    Routes to a self-hosted SD/FLUX endpoint or to the OpenAI Images API
    depending on `provider`.
    """
    if provider not in IMAGE_PROVIDERS:
        raise ValueError(f"unsupported image provider {provider!r}; one of {sorted(IMAGE_PROVIDERS)}")
    audit("image-gen-mcp", "generate_image", provider, size=size)

    if provider in SELF_HOSTED:
        endpoint = env("SD_ENDPOINT")
        # TODO: real call — POST {endpoint} with {"prompt": prompt, "size": size}
        #   resp = guarded_post(endpoint, json={"prompt": prompt, "width": ..., "height": ...})
        #   return ImageAsset(provider=provider, prompt=prompt, size=size, asset_uri=resp.json()["url"])
        _ = (endpoint, guarded_post, prompt)
        raise NotImplementedError("self-hosted SD/FLUX generate_image not yet wired")

    # OpenAI image models (dalle / gpt-image).
    headers = {"Authorization": f"Bearer {env('OPENAI_API_KEY')}"}
    # TODO: real call — POST OPENAI_IMAGES_URL with {"model": ..., "prompt": prompt, "size": size}
    _ = (headers, guarded_post, OPENAI_IMAGES_URL, prompt)
    raise NotImplementedError("OpenAI generate_image not yet wired")


@app.tool()
def generate_video(prompt: str, provider: str = "veo") -> VideoAsset:
    """Render an original short product/brand video via Google Veo.

    Inspiration only; never reproduce competitor footage or copyrighted content.
    """
    if provider != "veo":
        raise ValueError(f"unsupported video provider {provider!r}; only 'veo'")
    audit("image-gen-mcp", "generate_video", provider)
    key = env("GEMINI_API_KEY")
    # TODO: real call — POST {VEO_BASE}/models/veo-...:predictLongRunning?key={key}
    #   then poll the returned operation until the video URI is ready.
    _ = (key, guarded_post, VEO_BASE, prompt)
    raise NotImplementedError("Veo generate_video not yet wired")


if __name__ == "__main__":
    app.run()
