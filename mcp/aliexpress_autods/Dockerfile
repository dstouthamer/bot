# AliExpress Open Platform + AutoDS dropshipping sourcing MCP server.
FROM python:3.11-slim

WORKDIR /app

COPY mcp/aliexpress_autods/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

COPY mcp/__init__.py /app/mcp/__init__.py
COPY mcp/common /app/mcp/common
COPY mcp/aliexpress_autods /app/mcp/aliexpress_autods

ENV PYTHONUNBUFFERED=1
# Secrets injected at runtime: ALIEXPRESS_APP_KEY, ALIEXPRESS_APP_SECRET,
# ALIEXPRESS_ACCESS_TOKEN, AUTODS_API_TOKEN.
CMD ["python", "-m", "mcp.aliexpress_autods.server"]
