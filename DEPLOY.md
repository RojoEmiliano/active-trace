# Guía de Deploy — activia-trace

Stack: FastAPI + React 19 + PostgreSQL. Deploy con Docker Compose sobre Easypanel.

---

## Prerequisitos

- Servidor con Easypanel instalado (VPS Ubuntu 22.04 / 24.04 recomendado)
- Docker 24+ instalado en el servidor
- Dominio o subdominio apuntando a la IP del servidor
- Acceso SSH al servidor

---

## Variables de Entorno

Antes de deployar, generá los secretos:

```bash
# SECRET_KEY — JWT signing key (≥32 chars)
openssl rand -hex 32

# ENCRYPTION_KEY — AES-256 key (exactamente 32 chars)
openssl rand -hex 16   # 16 bytes hex = 32 chars

# POSTGRES_PASSWORD
openssl rand -hex 20
```

Variables requeridas en Easypanel:

| Variable | Descripción | Ejemplo |
|----------|-------------|---------|
| `SECRET_KEY` | JWT signing key (≥32 chars) | `abc123...` |
| `ENCRYPTION_KEY` | AES-256 key (exactamente 32 chars) | `abcdef1234567890abcdef1234567890` |
| `POSTGRES_PASSWORD` | Password de PostgreSQL (≥20 chars) | `super_secure_pass_123` |

Variables opcionales:

| Variable | Default | Descripción |
|----------|---------|-------------|
| `APP_ENV` | `production` | Entorno de la app |
| `LOG_LEVEL` | `INFO` | Nivel de logging |
| `N8N_WEBHOOK_URL` | `` (vacío) | URL webhook N8N para comunicaciones |
| `OTLP_ENDPOINT` | `` (vacío) | OpenTelemetry collector endpoint |
| `OTEL_SERVICE_NAME` | `activia-trace-api` | Nombre en observabilidad |
| `WORKER_INTERVAL_SECONDS` | `30` | Intervalo del worker de comunicaciones |

---

## Deploy con Easypanel

### 1. Crear el proyecto

En la UI de Easypanel:
1. Click en **New Project** → nombre: `activia-trace`
2. Click en **Add Service** → **Docker Compose**
3. Pegá el contenido de `docker-compose.prod.yml`

### 2. Configurar variables de entorno

En el panel de cada servicio (`api`, `worker`), ir a **Environment** y agregar:
- `SECRET_KEY`
- `ENCRYPTION_KEY`
- `POSTGRES_PASSWORD`

O bien, en la raíz del proyecto en Easypanel, configurar las variables a nivel proyecto (se inyectan en todos los servicios).

### 3. Configurar dominio y SSL

En el servicio `frontend`:
1. **Domains** → **Add Domain** → ingresá tu dominio (ej. `trace.tudominio.com`)
2. Easypanel provisiona el certificado SSL automáticamente via Let's Encrypt
3. El tráfico HTTPS entra al puerto 80 del contenedor frontend (Nginx)
4. Nginx redirige `/api/*` al servicio `api` internamente

### 4. Deploy

1. Click **Deploy** (Easypanel buildea y levanta todos los servicios)
2. El servicio `api` corre las migraciones Alembic automáticamente al arrancar (`entrypoint.sh`)
3. `worker` espera a que `api` esté healthy antes de iniciar
4. `frontend` espera a que `api` esté healthy antes de servir

### 5. Verificar

```bash
# Health check de la API
curl https://trace.tudominio.com/health

# OpenAPI docs
curl https://trace.tudominio.com/openapi.json | python -m json.tool | head -20
```

Esperado: `{"status": "ok"}` en `/health`.

---

## Deploy Manual (sin Easypanel)

Si querés levantar en cualquier servidor con Docker:

```bash
# Clonar el repo
git clone <repo-url> activia-trace
cd activia-trace

# Configurar variables (NO commitear este archivo)
cp backend/env.example backend/.env
# Editar backend/.env con los valores reales

# Crear archivo de env para docker-compose
cat > .env << EOF
SECRET_KEY=$(openssl rand -hex 32)
ENCRYPTION_KEY=$(openssl rand -hex 16)
POSTGRES_PASSWORD=$(openssl rand -hex 20)
APP_ENV=production
LOG_LEVEL=INFO
EOF

# Build y deploy
docker compose -f docker-compose.prod.yml up -d --build

# Ver logs
docker compose -f docker-compose.prod.yml logs -f api
```

---

## Migraciones

Las migraciones se corren automáticamente al arrancar el contenedor `api` vía `entrypoint.sh`.

Para correrlas manualmente:

```bash
# En el servidor, dentro del contenedor api
docker compose -f docker-compose.prod.yml exec api alembic -c alembic/alembic.ini upgrade head

# En desarrollo local
make migrate
```

Para crear una nueva migración (en desarrollo):

```bash
cd backend
alembic -c alembic/alembic.ini revision --autogenerate -m "descripcion_del_cambio"
```

---

## Desarrollo Local

```bash
# Setup inicial
cp backend/env.example backend/.env
# Editar backend/.env con DATABASE_URL local

# Levantar postgres
make db

# Correr migraciones
make migrate

# Levantar API (separado del docker-compose)
cd backend
uvicorn app.main:app --reload --port 8000

# Levantar frontend
cd frontend
npm run dev

# Tests
make test
make test-smoke    # solo E2E smoke tests
make test-coverage # con reporte HTML
```

---

## Arquitectura de Red (Producción)

```
Internet
    │ HTTPS :443
    ▼
[Easypanel / Nginx reverse proxy]  ← SSL termination, dominio → IP
    │ HTTP :80
    ▼
[frontend — Nginx 1.27]
    │ /api/*   proxy_pass → api:8000
    │ /*       serve index.html (SPA)
    │
    ├── [api — FastAPI :8000]
    │       │
    │       └── [postgres :5432] (internal only)
    │
    └── [worker] ← comparte red interna con api y postgres
```

Todos los servicios en la red interna `activia_internal` de Docker. Solo `frontend:80` está expuesto externamente (a través de Easypanel).

---

## Troubleshooting

**Las migraciones fallan al arrancar:**
```bash
docker compose -f docker-compose.prod.yml logs api | grep -i alembic
# Verificar que DATABASE_URL está configurado y postgres está healthy
```

**El frontend no llega al backend:**
```bash
# Verificar que api está corriendo
docker compose -f docker-compose.prod.yml ps
# Verificar nginx proxy
docker compose -f docker-compose.prod.yml exec frontend nginx -t
```

**El worker no arranca:**
```bash
# El worker espera a que api esté healthy (healthcheck 30s interval, 3 retries)
# Si api tarda en arrancar, worker puede fallar el primer intento — se reinicia automáticamente
docker compose -f docker-compose.prod.yml logs worker
```
