# active-trace

> **Proyecto en equipo.** Trabajo académico de la UTN hecho entre cuatro compañeros; el historial conserva la autoría de cada commit.
> **Mi parte (Emiliano Rojo):** la mayor parte del desarrollo, con agentes de IA: definí cada cambio con OpenSpec, dirigí la implementación y corregí lo que encontré al probar. Entre otras cosas, las liquidaciones, el panel del alumno y las pantallas de coordinación y finanzas.

Plataforma de gestión académica y trazabilidad multi-tenant para UTN.

Opera como capa de orquestación sobre Moodle: consolida calificaciones, detecta atrasos, gestiona comunicación saliente con aprobación, equipos docentes, encuentros, coloquios, liquidaciones de honorarios y auditoría completa.

## Stack

| Capa | Tecnología |
|------|-----------|
| Backend | Python 3.13 · FastAPI · SQLAlchemy 2.0 async · PostgreSQL |
| Frontend | React 19 · TypeScript · Vite · TanStack Query · Tailwind CSS v4 |
| Infra | Docker · docker-compose · Easypanel |
| Auth | JWT (access + refresh rotation) · Argon2id · AES-256 (PII) |

## Inicio rápido

### Con Docker (recomendado)

```bash
cp backend/.env.example backend/.env
# Editar backend/.env — SECRET_KEY y ENCRYPTION_KEY son obligatorios
docker compose up --build
```

| Servicio | URL |
|----------|-----|
| Frontend | http://localhost:3000 |
| API | http://localhost:8000 |
| API Docs | http://localhost:8000/docs |

Las migraciones se corren automáticamente al iniciar el contenedor `api`. Las siguientes veces solo `docker compose up`.

### Sin Docker (local)

```bash
# Backend (necesitás postgres en localhost:5432)
cd backend && pip install -e ".[dev]"
alembic -c alembic/alembic.ini upgrade heads
uvicorn app.main:app --reload

# Frontend
cd frontend && npm install && npm run dev   # http://localhost:5173
```

### Variables de entorno

Copiar `backend/.env.example` → `backend/.env`. Solo dos valores son obligatorios:

| Variable | Descripción |
|----------|-------------|
| `SECRET_KEY` | JWT signing key (≥ 32 chars) |
| `ENCRYPTION_KEY` | AES-256 key (exactamente 32 chars) |

El resto tiene defaults funcionales para desarrollo.

### Infraestructura Docker

| Archivo | Cuándo se usa |
|---------|--------------|
| `docker-compose.yml` | **Desarrollo local** — stack completo (postgres + api + frontend) |
| `docker-compose.override.yml` | Auto-mergeado en dev — agrega hot-reload de código para la API |
| `docker-compose.prod.yml` | **Producción / Easypanel** — nunca se usa localmente |

El `Makefile` agrupa los comandos frecuentes: `make up`, `make down`, `make logs`, `make test`, etc. Ver `make help`.

## Migraciones

```bash
# Desde el directorio backend/
cd backend
alembic -c alembic/alembic.ini upgrade heads   # plural obligatorio
```

> **Por qué `heads` (plural):** el historial de migraciones tiene una bifurcación entre
> `009_liquidaciones` y `009_coloquios` que converge en `016`. Alembic exige `heads` (plural)
> cuando hay más de un head activo en la cadena, aunque exista un merge posterior.
> Usar `head` (singular) falla en entorno limpio con "Multiple head revisions".

## Documentación

- `docs/ARQUITECTURA.md` — stack, clean architecture, estructura de directorios
- `knowledge-base/` — dominio, reglas de negocio, actores, flujos
- `CHANGES.md` — roadmap de implementación por changes
