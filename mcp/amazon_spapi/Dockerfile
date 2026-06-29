# Amazon Selling Partner API (EU) MCP server.
FROM python:3.11-slim

WORKDIR /app

COPY mcp/amazon_spapi/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

COPY mcp/__init__.py /app/mcp/__init__.py
COPY mcp/common /app/mcp/common
COPY mcp/amazon_spapi /app/mcp/amazon_spapi

ENV PYTHONUNBUFFERED=1
# Secrets injected at runtime: LWA_CLIENT_ID, LWA_CLIENT_SECRET,
# LWA_REFRESH_TOKEN, plus AWS creds/role for SigV4.
CMD ["python", "-m", "mcp.amazon_spapi.server"]
