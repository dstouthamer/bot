# TikTok Marketing API MCP server.
FROM python:3.11-slim

WORKDIR /app

# Install deps first for layer caching.
COPY mcp/tiktok_ads/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

# Shared helpers + this server. Run from repo root so `mcp.common.base` imports.
COPY mcp/__init__.py /app/mcp/__init__.py
COPY mcp/common /app/mcp/common
COPY mcp/tiktok_ads /app/mcp/tiktok_ads

ENV PYTHONUNBUFFERED=1
# Secrets injected at runtime: TIKTOK_ACCESS_TOKEN, TIKTOK_ADVERTISER_ID.
CMD ["python", "-m", "mcp.tiktok_ads.server"]
