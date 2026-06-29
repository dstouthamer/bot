# Single shared image for every Python service in the stack (agents + MCP
# servers). Each service overrides `command` in docker-compose to run its
# entrypoint. Keeping one image avoids 11 Dockerfiles drifting apart; the
# per-server Dockerfiles under mcp/*/ remain for standalone deployment.
FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONPATH=/app

WORKDIR /app

# System deps for psycopg + builds.
RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential libpq-dev curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Default command is overridden per-service in docker-compose.yml.
CMD ["python", "-c", "print('override me via docker-compose command')"]
