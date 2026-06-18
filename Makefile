# Makefile — activia-trace QA commands
# Usage: make <target>
#
# Prerequisites:
#   - Docker + docker-compose installed
#   - backend/.env created from backend/.env.example
#   - Python 3.13 + pip (for backend tests)
#   - Node.js 20+ + npm (for frontend tests)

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
	docker-compose exec postgres psql -U activia -c "CREATE DATABASE activia_trace_test;" 2>/dev/null || true

# ── Migraciones ───────────────────────────────────────────────────────────────
migrate:
	cd backend && alembic -c alembic/alembic.ini upgrade heads

migrate-status:
	cd backend && alembic -c alembic/alembic.ini current

migrate-history:
	cd backend && alembic -c alembic/alembic.ini history --verbose

# ── Tests ─────────────────────────────────────────────────────────────────────
test: test-backend test-frontend

test-backend:
	@echo "──────────────────────────────────────────────────────"
	@echo " Backend tests (pytest)"
	@echo "──────────────────────────────────────────────────────"
	cd backend && python -m pytest tests/ -v --tb=short

test-frontend:
	@echo "──────────────────────────────────────────────────────"
	@echo " Frontend tests (vitest)"
	@echo "──────────────────────────────────────────────────────"
	cd frontend && npm run test

test-smoke:
	@echo "──────────────────────────────────────────────────────"
	@echo " Smoke tests E2E (pytest -m smoke)"
	@echo "──────────────────────────────────────────────────────"
	cd backend && python -m pytest tests/test_smoke_e2e.py -v --tb=short -m smoke

test-coverage:
	@echo "──────────────────────────────────────────────────────"
	@echo " Coverage report"
	@echo "──────────────────────────────────────────────────────"
	cd backend && python -m pytest tests/ --cov=app --cov-report=html --cov-report=term-missing
	cd frontend && npm run test:coverage

# ── Lint / type check ─────────────────────────────────────────────────────────
lint:
	cd frontend && npm run lint
