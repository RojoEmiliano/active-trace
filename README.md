# active-trace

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

```bash
# Backend
cd backend
python -m uvicorn app.main:app --reload

# Frontend
cd frontend
npm install
npm run dev
```

Ver `docker-compose.yml` para levantar el entorno completo con PostgreSQL.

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
