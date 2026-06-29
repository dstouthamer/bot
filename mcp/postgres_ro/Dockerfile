# Read-only Postgres MCP server.
FROM python:3.11-slim

WORKDIR /app

# Install deps first for layer caching.
COPY mcp/postgres_ro/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

# Bring in the shared helpers + this server. The `mcp` package path is preserved
# so `from mcp.common.base import ...` resolves.
COPY mcp/__init__.py /app/mcp/__init__.py
COPY mcp/common /app/mcp/common
COPY mcp/postgres_ro /app/mcp/postgres_ro

ENV PYTHONUNBUFFERED=1
# DATABASE_URL_RO must point at the mcp_readonly role (least privilege).
CMD ["python", "-m", "mcp.postgres_ro.server"]
