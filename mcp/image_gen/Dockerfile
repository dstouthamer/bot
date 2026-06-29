# Generative-media director MCP server.
FROM python:3.11-slim

WORKDIR /app

# Install deps first for layer caching.
COPY mcp/image_gen/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

# Shared helpers + this server. Run from repo root so `mcp.common.base` imports.
COPY mcp/__init__.py /app/mcp/__init__.py
COPY mcp/common /app/mcp/common
COPY mcp/image_gen /app/mcp/image_gen

ENV PYTHONUNBUFFERED=1
# Secrets injected at runtime: SD_ENDPOINT, OPENAI_API_KEY, GEMINI_API_KEY.
CMD ["python", "-m", "mcp.image_gen.server"]
