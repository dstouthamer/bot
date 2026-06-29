# Channable / ChannelEngine feed MCP server.
FROM python:3.11-slim

WORKDIR /app

# Install deps first for layer caching.
COPY mcp/channable/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

# Shared helpers + this server. Run from repo root so `mcp.common.base` imports.
COPY mcp/__init__.py /app/mcp/__init__.py
COPY mcp/common /app/mcp/common
COPY mcp/channable /app/mcp/channable

ENV PYTHONUNBUFFERED=1
# Secrets injected at runtime: CHANNABLE_API_TOKEN.
CMD ["python", "-m", "mcp.channable.server"]
