# Qdrant vector-store MCP server.
FROM python:3.11-slim

WORKDIR /app

COPY mcp/qdrant/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

COPY mcp/__init__.py /app/mcp/__init__.py
COPY mcp/common /app/mcp/common
COPY mcp/qdrant /app/mcp/qdrant

ENV PYTHONUNBUFFERED=1
# QDRANT_URL must point at the Qdrant instance (e.g. http://qdrant:6333).
CMD ["python", "-m", "mcp.qdrant.server"]
