## 1. Backend — seed aviso

- [x] 1.1 Crear migration `20260617_0004_026_seed_aviso_dev.py` con un aviso `alcance=Global`, `severidad=Info`, `requiere_ack=True`, sin fecha de fin

## 2. Frontend — página

- [x] 2.1 Crear `frontend/src/features/alumno/pages/MisAvisosPage.tsx` con `SeveridadBadge` (maneja capitalización del backend) y `AvisoCard` con botón "Confirmar lectura"
- [x] 2.2 El botón ack llama `postAck(id)` e invalida `["avisos", "feed"]` — el aviso desaparece del feed tras confirmar
- [x] 2.3 Empty state: "No hay avisos activos por el momento."

## 3. Frontend — hook

- [x] 3.1 Agregar `useMisAvisos()` en `useAlumno.ts` con `queryKey: ["avisos", "feed"]` y `queryFn: getAvisos`

## 4. Frontend — navegación

- [x] 4.1 Agregar lazy import + ruta `/mis-avisos` (gate: `coloquios:reservar`) en `router.tsx`
- [x] 4.2 Agregar ítem "Mis Avisos" 🔔 en grupo "Docencia" de `menuConfig.ts`, antes de "Mis Notas"
