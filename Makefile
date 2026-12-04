.PHONY: up down logs install migrate revision test lint run web

up:
	docker compose up -d

down:
	docker compose down

logs:
	docker compose logs -f

install:
	cd backend && python3 -m venv .venv && .venv/bin/pip install -e ".[dev]"

install-ocr:
	cd backend && .venv/bin/pip install -e ".[dev,ocr]"

migrate:
	cd backend && .venv/bin/alembic upgrade head

revision:
	cd backend && .venv/bin/alembic revision --autogenerate -m "$(m)"

test:
	cd backend && .venv/bin/pytest

lint:
	cd backend && .venv/bin/ruff check app tests

run:
	cd backend && .venv/bin/uvicorn app.main:app --reload --port 8000

web:
	cd frontend && npm run dev
