## ADDED Requirements

### Requirement: Scaffolding del proyecto SPA
El sistema SHALL tener un proyecto frontend en el directorio `frontend/` de la raíz del repositorio, inicializado con Vite + React 19 + TypeScript estricto. El proyecto SHALL compilar sin errores de TypeScript con `strict: true` en `tsconfig.json`. No SHALL existir ningún uso de `any` implícito o explícito.

#### Scenario: Proyecto inicializado y tipado
- **WHEN** se ejecuta `tsc --noEmit` en el directorio `frontend/`
- **THEN** no se producen errores de compilación

#### Scenario: Configuración de Vite correcta
- **WHEN** se ejecuta `vite build` en el directorio `frontend/`
- **THEN** se genera un bundle de producción sin warnings de configuración

### Requirement: Estructura de directorios feature-based
El proyecto SHALL seguir la estructura `frontend/src/features/{nombre-feature}/{components,hooks,services,types,pages}/`. El directorio `frontend/src/shared/` SHALL contener utilidades reutilizables entre features: `services/api.ts` (cliente HTTP), `components/` (UI compartida) y `hooks/` (hooks transversales).

#### Scenario: Estructura de directorios presente
- **WHEN** se inspecciona `frontend/src/`
- **THEN** existen los directorios `features/` y `shared/services/`, `shared/components/`, `shared/hooks/`

#### Scenario: Feature de auth en su lugar
- **WHEN** se inspecciona `frontend/src/features/auth/`
- **THEN** existen los subdirectorios `components/`, `hooks/`, `services/`, `types/`, `pages/`

### Requirement: Tailwind CSS v4 configurado como CSS-first
El proyecto SHALL usar Tailwind CSS v4 con configuración CSS-first mediante directiva `@theme` en el archivo CSS principal. No SHALL existir un archivo `tailwind.config.ts` ni `tailwind.config.js`. No SHALL usarse CSS Modules. Los estilos inline SHALL estar restringidos a valores dinámicos que no puedan expresarse con clases utilitarias.

#### Scenario: Sin archivo de configuración JS/TS de Tailwind
- **WHEN** se busca `tailwind.config.ts` o `tailwind.config.js` en `frontend/`
- **THEN** no se encuentra ningún archivo con ese nombre

#### Scenario: Directiva @theme presente
- **WHEN** se inspecciona el archivo CSS principal de `frontend/src/`
- **THEN** contiene al menos una directiva `@theme` con variables de diseño del sistema

### Requirement: TanStack Query configurado globalmente
El proyecto SHALL tener un `QueryClientProvider` en el árbol de componentes raíz. Todos los fetches del backend SHALL realizarse a través de hooks de TanStack Query definidos en la capa `features/{nombre}/services/`. No SHALL realizarse llamadas directas a Axios fuera de esa capa.

#### Scenario: QueryClientProvider en el árbol raíz
- **WHEN** se renderiza la aplicación
- **THEN** el componente raíz está envuelto en `QueryClientProvider`

#### Scenario: Fetch a través de hooks de TanStack Query
- **WHEN** un componente necesita datos del backend
- **THEN** usa un hook de `useQuery` o `useMutation` definido en la capa `services/` de su feature

### Requirement: React Router configurado con rutas lazy-loaded
El proyecto SHALL usar React Router DOM para la navegación SPA. Las páginas SHALL cargarse de forma lazy (`React.lazy` + `Suspense`) para optimizar el bundle inicial. El router SHALL estar configurado centralmente en `frontend/src/app/` o equivalente.

#### Scenario: Páginas lazy-loaded
- **WHEN** se analiza el bundle de producción
- **THEN** cada página genera un chunk separado (code splitting)

#### Scenario: Rutas definidas centralmente
- **WHEN** se navega a una URL válida de la aplicación
- **THEN** se renderiza el componente de página correspondiente sin recargar la página

### Requirement: Componentes React < 200 LOC
Cada archivo de componente React SHALL tener como máximo 200 líneas de código. Los componentes SHALL ser funcionales (sin class components). No SHALL usarse `forwardRef` — las refs se pasan como props directamente (API de React 19).

#### Scenario: Límite de LOC respetado
- **WHEN** se audita cualquier archivo `.tsx` en `frontend/src/`
- **THEN** ninguno supera las 200 líneas de código

#### Scenario: Sin class components
- **WHEN** se busca `extends Component` o `extends PureComponent` en `frontend/src/`
- **THEN** no se encuentra ninguna coincidencia
