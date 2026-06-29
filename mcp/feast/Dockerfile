# Feast feature-store MCP server.
FROM python:3.11-slim

WORKDIR /app

COPY mcp/feast/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

COPY mcp/__init__.py /app/mcp/__init__.py
COPY mcp/common /app/mcp/common
COPY mcp/feast /app/mcp/feast
# The Feast repo definition (feature_store.yaml + features.py) lives here.
COPY brain/feast_repo /app/brain/feast_repo

ENV PYTHONUNBUFFERED=1
# FEAST_REPO must point at the mounted feast repo (e.g. /app/brain/feast_repo).
CMD ["python", "-m", "mcp.feast.server"]
