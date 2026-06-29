# Google Ads API MCP server.
FROM python:3.11-slim

WORKDIR /app

# Install deps first for layer caching.
COPY mcp/google_ads/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

# Shared helpers + this server. Run from repo root so `mcp.common.base` imports.
COPY mcp/__init__.py /app/mcp/__init__.py
COPY mcp/common /app/mcp/common
COPY mcp/google_ads /app/mcp/google_ads

ENV PYTHONUNBUFFERED=1
# Secrets injected at runtime: GOOGLE_ADS_DEVELOPER_TOKEN, GOOGLE_ADS_CLIENT_ID,
# GOOGLE_ADS_CLIENT_SECRET, GOOGLE_ADS_REFRESH_TOKEN, GOOGLE_ADS_CUSTOMER_ID.
CMD ["python", "-m", "mcp.google_ads.server"]
