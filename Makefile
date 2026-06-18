# Makefile — activia-trace QA commands
# Usage: make <target>
#
# Prerequisites:
#   - Docker + docker-compose installed
#   - backend/.env created from backend/.env.example

# Read secrets from backend/.env (never hardcode passwords)
-include backend/.env
export

POSTGRES_PASSWORD ?= changeme
DB_USER           := activia
DB_HOST           := postgres
DB_NAME           := activia_trace
DB_NAME_TEST      := activia_trace_test
DB_URL            := postgresql+asyncpg://$(DB_USER):$(POSTGRES_PASSWORD)@$(DB_HOST):5432/$(DB_NAME)
DB_URL_TEST       := postgresql+asyncpg://$(DB_USER):$(POSTGRES_PASSWORD)@$(DB_HOST):5432/$(DB_NAME_TEST)
DOCKER_NETWORK    := $(shell docker network ls --filter name=active-trace --format '{{.Name}}' | head -1)

.PHONY: help up up-d down db logs shell-api migrate migrate-status migrate-history test test-backend test-frontend test-smoke test-coverage lint

# ── Help ──────────────────────────────────────────────────────────────────────
help:
	@echo ""
	@echo "activia-trace — comandos disponibles"
	@echo "─────────────────────────────────────────────────────"
	@echo "  make up              Levanta postgres + api + frontend (stack completo)"
	@echo "  make up-d            Ídem en background (detached)"
	@echo "  make down            Para y borra los contenedores"
	@echo "  make logs            Tail de logs de todos los servicios"
	@echo "  make shell-api       Shell interactivo en el contenedor api"
	@echo "  make db              Levanta solo postgres (para correr el backend local)"
	@echo "  make migrate         Corre las migraciones Alembic contra DATABASE_URL"
	@echo ""
	@echo "  make test            Corre TODOS los tests (backend + frontend)"
	@echo "  make test-backend    pytest — tests de backend contra DB de test"
	@echo "  make test-frontend   vitest run — tests de frontend"
	@echo "  make test-smoke      Solo los tests marcados como @pytest.mark.smoke"
	@echo "  make test-coverage   pytest + cobertura HTML"
	@echo ""
	@echo "Setup inicial:"
	@echo "  1. cp backend/.env.example backend/.env"
	@echo "  2. Editar backend/.env con claves reales"
	@echo "  3. make db"
	@echo "  4. make migrate"
	@echo "  5. make test"
	@echo ""

# ── Docker ────────────────────────────────────────────────────────────────────
up:
	docker-compose up --build

up-d:
	docker-compose up -d --build

down:
	docker-compose down -v

logs:
	docker-compose logs -f

shell-api:
	docker-compose exec api sh

db:
	docker-compose up -d postgres
	@echo "Esperando que postgres esté listo..."
	@docker-compose exec postgres pg_isready -U activia -d activia_trace || sleep 5
	@echo "Creando base de datos de test si no existe..."
	docker-compose exec postgres psql -U activia -d activia_trace -c "CREATE DATABASE activia_trace_test;" 2>/dev/null || true

# ── Migraciones ───────────────────────────────────────────────────────────────
migrate:
	docker-compose exec api alembic -c alembic/alembic.ini upgrade heads

migrate-status:
	docker-compose exec api alembic -c alembic/alembic.ini current

migrate-history:
	docker-compose exec api alembic -c alembic/alembic.ini history --verbose

# ── Tests ─────────────────────────────────────────────────────────────────────
test: test-backend test-frontend

test-backend: db
	@echo "──────────────────────────────────────────────────────"
	@echo " Backend tests (pytest — Docker)"
	@echo "──────────────────────────────────────────────────────"
	docker build --target test -t activia-trace-test ./backend
	docker run --rm --network $(shell docker network ls --filter name=active-trace --format '{{.Name}}' | head -1) \
		-e DATABASE_URL=$(DB_URL) \
		-e DATABASE_URL_TEST=$(DB_URL_TEST) \
		-e SECRET_KEY=$(SECRET_KEY) \
		-e ENCRYPTION_KEY=$(ENCRYPTION_KEY) \
		activia-trace-test

test-frontend:
	@echo "──────────────────────────────────────────────────────"
	@echo " Frontend tests (vitest — Docker)"
	@echo "──────────────────────────────────────────────────────"
	docker-compose run --rm frontend npm run test

test-smoke:
	@echo "──────────────────────────────────────────────────────"
	@echo " Smoke tests E2E (pytest -m smoke — Docker)"
	@echo "──────────────────────────────────────────────────────"
	docker run --rm --network $(shell docker network ls --filter name=active-trace --format '{{.Name}}' | head -1) \
		-e DATABASE_URL=$(DB_URL) \
		-e DATABASE_URL_TEST=$(DB_URL_TEST) \
		-e SECRET_KEY=$(SECRET_KEY) \
		-e ENCRYPTION_KEY=$(ENCRYPTION_KEY) \
		activia-trace-test python -m pytest tests/test_smoke_e2e.py -v --tb=short -m smoke

test-coverage:
	@echo "──────────────────────────────────────────────────────"
	@echo " Coverage report (Docker)"
	@echo "──────────────────────────────────────────────────────"
	docker build --target test -t activia-trace-test ./backend
	docker run --rm --network $(shell docker network ls --filter name=active-trace --format '{{.Name}}' | head -1) \
		-e DATABASE_URL=$(DB_URL) \
		-e DATABASE_URL_TEST=$(DB_URL_TEST) \
		-e SECRET_KEY=$(SECRET_KEY) \
		-e ENCRYPTION_KEY=$(ENCRYPTION_KEY) \
		activia-trace-test python -m pytest tests/ --cov=app --cov-report=term-missing
	cd frontend && npm run test:coverage

# ── Lint / type check ─────────────────────────────────────────────────────────
lint:
	cd frontend && npm run lint
