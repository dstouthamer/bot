# Meta Marketing API MCP server.
FROM python:3.11-slim

WORKDIR /app

# Install deps first for layer caching.
COPY mcp/meta_ads/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

# Shared helpers + this server. Run from repo root so `mcp.common.base` imports.
COPY mcp/__init__.py /app/mcp/__init__.py
COPY mcp/common /app/mcp/common
COPY mcp/meta_ads /app/mcp/meta_ads

ENV PYTHONUNBUFFERED=1
# Secrets injected at runtime: META_ACCESS_TOKEN, META_AD_ACCOUNT_ID.
CMD ["python", "-m", "mcp.meta_ads.server"]
