# Tasks: docker-dev-experience

## Phase 1: Docker

- [x] 1.1 Agregar servicio `frontend` a `docker-compose.yml` (puerto 3000)
- [x] 1.2 Actualizar comentario de header en `docker-compose.yml` con URLs y prereqs

## Phase 2: Makefile

- [x] 2.1 Actualizar `.PHONY` y texto de help para reflejar el stack completo
- [x] 2.2 Agregar targets `logs` y `shell-api`

## Phase 3: Documentación

- [x] 3.1 Reescribir sección "Inicio rápido" del README con quickstart Docker-first
- [x] 3.2 Agregar tabla de URLs, tabla de vars de entorno y tabla de compose-files

## Phase 4: Fix de infraestructura (descubierto en verify)

- [x] 4.1 Corregir `tsconfig.json`: target/lib ES2020 → ES2022 (Array.at() requiere ES2022; build de Docker lo detectó)
