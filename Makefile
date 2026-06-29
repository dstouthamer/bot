.PHONY: help up down infra mcp agents logs test fmt seed psql

help:
	@echo "Targets:"
	@echo "  make infra    - start postgres + qdrant"
	@echo "  make mcp      - start all MCP servers"
	@echo "  make up       - start infra + MCP + n8n"
	@echo "  make agents   - start the orchestrator (autonomous; opt-in)"
	@echo "  make test     - run unit tests (brain, guardrails)"
	@echo "  make down     - stop everything"
	@echo "  make psql     - open a psql shell on the ecommerce DB"

infra:
	docker compose up -d postgres qdrant

mcp: infra
	docker compose up -d mcp-postgres-ro mcp-qdrant mcp-feast \
		mcp-bol mcp-amazon mcp-aliexpress \
		mcp-channable mcp-meta mcp-google mcp-tiktok mcp-image-gen

up: mcp
	docker compose up -d n8n

agents:
	docker compose --profile agents up -d orchestrator

logs:
	docker compose logs -f --tail=100

down:
	docker compose down

test:
	PYTHONPATH=. pytest -q

psql:
	docker compose exec postgres psql -U $${POSTGRES_USER:-ecommerce} -d ecommerce
