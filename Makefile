.PHONY: venv up down test lint

venv:
	python -m venv venv
	./venv/bin/python -m pip install --upgrade pip
	./venv/bin/pip install -e "./backend[dev]"

up:
	docker compose up --build -d

down:
	docker compose down

test:
	cd backend && pytest --cov=accounts --cov=audit --cov=common --cov=catalog --cov=inventory --cov=cart --cov-report=term-missing
	cd frontend && npm test

lint:
	cd backend && ruff check . && mypy accounts audit common catalog inventory cart config
	cd frontend && npm run lint && npm run typecheck
