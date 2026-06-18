# frontend/Dockerfile — Multi-stage build para activia-trace SPA
#
# Stage 1: builder  — instala deps y buildea con Vite
# Stage 2: runtime  — Nginx sirviendo el build estático
#
# El Nginx también hace proxy de /api/* al servicio backend (ver nginx.conf).
# Buildear:
#   docker build -t activia-trace-frontend:latest .

# ── Stage 1: builder ─────────────────────────────────────────────────────────
FROM node:20-alpine AS builder

WORKDIR /build

# VITE_API_BASE_URL vacío = URLs relativas (Nginx hace proxy /api → api:8000)
# Sobreescribir con la URL real solo si el frontend se despliega sin proxy.
ARG VITE_API_BASE_URL=""
ENV VITE_API_BASE_URL=$VITE_API_BASE_URL

# Copiar manifests primero (layer cache)
COPY package.json package-lock.json* ./

RUN npm ci --prefer-offline

# Copiar código fuente
COPY . .

# Build de producción — VITE_API_BASE_URL queda embebido en el bundle
RUN npm run build

# ── Stage 2: runtime ─────────────────────────────────────────────────────────
FROM nginx:1.27-alpine AS runtime

# Copiar el build de Vite al directorio de Nginx
COPY --from=builder /build/dist /usr/share/nginx/html

# Copiar configuración de Nginx (SPA + proxy)
COPY nginx.conf /etc/nginx/conf.d/default.conf

# Exponer puerto HTTP
EXPOSE 80

# Healthcheck
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD wget -qO- http://127.0.0.1/health || exit 1

CMD ["nginx", "-g", "daemon off;"]
