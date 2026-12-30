.PHONY: up down api worker web admin test

up:
	docker compose up -d

down:
	docker compose down

api:
	cd apps/api && uv run uvicorn vidforge.main:app --reload --host 0.0.0.0 --port 8000

worker:
	cd apps/api && uv run arq vidforge.workers.arq_worker.WorkerSettings

web:
	cd apps/web && pnpm dev

admin:
	cd apps/admin && pnpm dev

test:
	cd apps/api && uv run pytest -v
