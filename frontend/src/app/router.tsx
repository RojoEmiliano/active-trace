/**
 * app/router.tsx — Central React Router DOM configuration.
 *
 * All page components are lazy-loaded (React.lazy + Suspense) for code splitting.
 * Private routes are wrapped in <RequireAuth>. Permission-guarded routes pass
 * the `permission` prop.
 *
 * Design D-04: <RequireAuth> is the canonical guard pattern.
 */
import { lazy, Suspense } from "react";
import { createBrowserRouter, type RouteObject } from "react-router-dom";
import { RequireAuth } from "@/shared/components/RequireAuth";
import { AppLayout } from "@/shared/components/AppLayout";
import { ForbiddenPage } from "@/shared/components/ForbiddenPage";

// ---------------------------------------------------------------------------
// Lazy-loaded page components
// ---------------------------------------------------------------------------

const LoginPage = lazy(() =>
  import("@/features/auth/pages/LoginPage").then((m) => ({ default: m.LoginPage }))
);
const MfaPage = lazy(() =>
  import("@/features/auth/pages/MfaPage").then((m) => ({ default: m.MfaPage }))
);
const ForgotPasswordPage = lazy(() =>
  import("@/features/auth/pages/ForgotPasswordPage").then((m) => ({
    default: m.ForgotPasswordPage,
  }))
);
const ResetPasswordPage = lazy(() =>
  import("@/features/auth/pages/ResetPasswordPage").then((m) => ({
    default: m.ResetPasswordPage,
  }))
);
const DashboardPage = lazy(() =>
  import("@/features/dashboard/pages/DashboardPage").then((m) => ({
    default: m.DashboardPage,
  }))
);

// Guardias module
const GuardiasPage = lazy(() =>
  import("@/features/guardias/pages/GuardiasPage").then((m) => ({
    default: m.GuardiasPage,
  }))
);

// Perfil module
const PerfilPage = lazy(() =>
  import("@/features/perfil/pages/PerfilPage").then((m) => ({
    default: m.PerfilPage,
  }))
);

// Inbox module
const InboxPage = lazy(() =>
  import("@/features/inbox/pages/InboxPage").then((m) => ({
    default: m.InboxPage,
  }))
);

// Coloquios alumno module
const ColoquiosAlumnoPage = lazy(() =>
  import("@/features/coloquios/pages/ColoquiosAlumnoPage").then((m) => ({
    default: m.ColoquiosAlumnoPage,
  }))
);

// Alumno module
const MiSituacionPage = lazy(() =>
  import("@/features/alumno/pages/MiSituacionPage").then((m) => ({
    default: m.MiSituacionPage,
  }))
);
const MisAvisosPage = lazy(() =>
  import("@/features/alumno/pages/MisAvisosPage").then((m) => ({
    default: m.MisAvisosPage,
  }))
);

// Coordinacion module
const MisEquiposPage = lazy(() =>
  import("@/features/coordinacion/equipos/pages/MisEquiposPage").then((m) => ({
    default: m.MisEquiposPage,
  }))
);
const EquiposPage = lazy(() =>
  import("@/features/coordinacion/equipos/pages/EquiposPage").then((m) => ({
    default: m.EquiposPage,
  }))
);
const AsignacionMasivaPage = lazy(() =>
  import("@/features/coordinacion/equipos/pages/AsignacionMasivaPage").then((m) => ({
    default: m.AsignacionMasivaPage,
  }))
);
const ClonarEquipoPage = lazy(() =>
  import("@/features/coordinacion/equipos/pages/ClonarEquipoPage").then((m) => ({
    default: m.ClonarEquipoPage,
  }))
);
const AvisosPage = lazy(() =>
  import("@/features/coordinacion/avisos/pages/AvisosPage").then((m) => ({
    default: m.AvisosPage,
  }))
);
const TareasPage = lazy(() =>
  import("@/features/coordinacion/tareas/pages/TareasPage").then((m) => ({
    default: m.TareasPage,
  }))
);
const MonitorCoordinacionPage = lazy(() =>
  import("@/features/coordinacion/monitor/pages/MonitorPage").then((m) => ({
    default: m.MonitorPage,
  }))
);
const EncuentrosAdminPage = lazy(() =>
  import("@/features/coordinacion/encuentros/pages/EncuentrosAdminPage").then((m) => ({
    default: m.EncuentrosAdminPage,
  }))
);
const ColoquiosPage = lazy(() =>
  import("@/features/coordinacion/coloquios/pages/ColoquiosPage").then((m) => ({
    default: m.ColoquiosPage,
  }))
);

// Finanzas module
const LiquidacionesPage = lazy(() =>
  import("@/features/finanzas/pages/LiquidacionesPage").then((m) => ({
    default: m.LiquidacionesPage,
  }))
);
const GrillaSalarialPage = lazy(() =>
  import("@/features/finanzas/pages/GrillaSalarialPage").then((m) => ({
    default: m.GrillaSalarialPage,
  }))
);
const FacturasPage = lazy(() =>
  import("@/features/finanzas/pages/FacturasPage").then((m) => ({
    default: m.FacturasPage,
  }))
);
const HistorialPage = lazy(() =>
  import("@/features/finanzas/pages/HistorialPage").then((m) => ({
    default: m.HistorialPage,
  }))
);

// Admin module
const CarrerasPage = lazy(() =>
  import("@/features/admin/pages/CarrerasPage").then((m) => ({
    default: m.CarrerasPage,
  }))
);
const CohortesPage = lazy(() =>
  import("@/features/admin/pages/CohortesPage").then((m) => ({
    default: m.CohortesPage,
  }))
);
const MateriasPage = lazy(() =>
  import("@/features/admin/pages/MateriasPage").then((m) => ({
    default: m.MateriasPage,
  }))
);
const UsuariosPage = lazy(() =>
  import("@/features/admin/pages/UsuariosPage").then((m) => ({
    default: m.UsuariosPage,
  }))
);
const AuditoriaPage = lazy(() =>
  import("@/features/admin/pages/AuditoriaPage").then((m) => ({
    default: m.AuditoriaPage,
  }))
);
const ProgramasPage = lazy(() =>
  import("@/features/admin/pages/ProgramasPage").then((m) => ({
    default: m.ProgramasPage,
  }))
);
const FechasAcademicasPage = lazy(() =>
  import("@/features/admin/pages/FechasAcademicasPage").then((m) => ({
    default: m.FechasAcademicasPage,
  }))
);

// Padron module
const PadronImportPage = lazy(() =>
  import("@/features/padron/pages/PadronImportPage").then((m) => ({
    default: m.PadronImportPage,
  }))
);

// Comision module
const ComisionHubPage = lazy(() =>
  import("@/features/comision/pages/ComisionHubPage").then((m) => ({
    default: m.ComisionHubPage,
  }))
);
const ImportarCalificacionesPage = lazy(() =>
  import("@/features/comision/pages/ImportarCalificacionesPage").then((m) => ({
    default: m.ImportarCalificacionesPage,
  }))
);
const TablaAtrasadosPage = lazy(() =>
  import("@/features/comision/pages/TablaAtrasadosPage").then((m) => ({
    default: m.TablaAtrasadosPage,
  }))
);
const ComunicarAtrasadosPage = lazy(() =>
  import("@/features/comision/pages/ComunicarAtrasadosPage").then((m) => ({
    default: m.ComunicarAtrasadosPage,
  }))
);
const MonitorSeguimientoPage = lazy(() =>
  import("@/features/comision/pages/MonitorSeguimientoPage").then((m) => ({
    default: m.MonitorSeguimientoPage,
  }))
);
const ConfigUmbralPage = lazy(() =>
  import("@/features/comision/pages/ConfigUmbralPage").then((m) => ({
    default: m.ConfigUmbralPage,
  }))
);
const RankingPage = lazy(() =>
  import("@/features/comision/pages/RankingPage").then((m) => ({
    default: m.RankingPage,
  }))
);
const NotasFinalesPage = lazy(() =>
  import("@/features/comision/pages/NotasFinalesPage").then((m) => ({
    default: m.NotasFinalesPage,
  }))
);

// ---------------------------------------------------------------------------
// Route fallback
// ---------------------------------------------------------------------------

const PageFallback = () => (
  <div className="flex items-center justify-center min-h-screen">
    <span className="text-neutral-400 text-sm">Cargando...</span>
  </div>
);

// ---------------------------------------------------------------------------
// Route definitions
// ---------------------------------------------------------------------------

const routes: RouteObject[] = [
  // Public routes
  {
    path: "/login",
    element: (
      <Suspense fallback={<PageFallback />}>
        <LoginPage />
      </Suspense>
    ),
  },
  {
    path: "/login/2fa",
    element: (
      <Suspense fallback={<PageFallback />}>
        <MfaPage />
      </Suspense>
    ),
  },
  {
    path: "/forgot-password",
    element: (
      <Suspense fallback={<PageFallback />}>
        <ForgotPasswordPage />
      </Suspense>
    ),
  },
  {
    path: "/reset-password",
    element: (
      <Suspense fallback={<PageFallback />}>
        <ResetPasswordPage />
      </Suspense>
    ),
  },
  {
    path: "/forbidden",
    element: <ForbiddenPage />,
  },
  // Authenticated shell
  {
    element: (
      <RequireAuth>
        <AppLayout />
      </RequireAuth>
    ),
    children: [
      {
        path: "/",
        element: (
          <Suspense fallback={<PageFallback />}>
            <DashboardPage />
          </Suspense>
        ),
      },
      // Guardias
      {
        path: "/guardias",
        element: (
          <RequireAuth permission="guardias:registrar">
            <Suspense fallback={<PageFallback />}>
              <GuardiasPage />
            </Suspense>
          </RequireAuth>
        ),
      },
      // Perfil propio (cualquier usuario autenticado)
      {
        path: "/perfil",
        element: (
          <Suspense fallback={<PageFallback />}>
            <PerfilPage />
          </Suspense>
        ),
      },
      // Inbox / mensajería interna (cualquier usuario autenticado)
      {
        path: "/inbox",
        element: (
          <Suspense fallback={<PageFallback />}>
            <InboxPage />
          </Suspense>
        ),
      },
      // Coloquios del alumno
      {
        path: "/mis-coloquios",
        element: (
          <RequireAuth permission="coloquios:reservar">
            <Suspense fallback={<PageFallback />}>
              <ColoquiosAlumnoPage />
            </Suspense>
          </RequireAuth>
        ),
      },
      // Situación académica del alumno
      {
        path: "/mis-notas",
        element: (
          <RequireAuth permission="coloquios:reservar">
            <Suspense fallback={<PageFallback />}>
              <MiSituacionPage />
            </Suspense>
          </RequireAuth>
        ),
      },
      // Avisos del alumno
      {
        path: "/mis-avisos",
        element: (
          <RequireAuth permission="coloquios:reservar">
            <Suspense fallback={<PageFallback />}>
              <MisAvisosPage />
            </Suspense>
          </RequireAuth>
        ),
      },
      // Mis Equipos (vista docente)
      {
        path: "/mis-equipos",
        element: (
          <RequireAuth permission="equipos:ver-propios">
            <Suspense fallback={<PageFallback />}>
              <MisEquiposPage />
            </Suspense>
          </RequireAuth>
        ),
      },
      // Coordinacion routes
      {
        path: "/coordinacion/equipos",
        element: (
          <RequireAuth permission="equipos:asignar">
            <Suspense fallback={<PageFallback />}>
              <EquiposPage />
            </Suspense>
          </RequireAuth>
        ),
      },
      {
        path: "/coordinacion/equipos/masiva",
        element: (
          <RequireAuth permission="equipos:asignar">
            <Suspense fallback={<PageFallback />}>
              <AsignacionMasivaPage />
            </Suspense>
          </RequireAuth>
        ),
      },
      {
        path: "/coordinacion/equipos/clonar",
        element: (
          <RequireAuth permission="equipos:asignar">
            <Suspense fallback={<PageFallback />}>
              <ClonarEquipoPage />
            </Suspense>
          </RequireAuth>
        ),
      },
      {
        path: "/coordinacion/avisos",
        element: (
          <RequireAuth permission="avisos:publicar">
            <Suspense fallback={<PageFallback />}>
              <AvisosPage />
            </Suspense>
          </RequireAuth>
        ),
      },
      {
        path: "/coordinacion/tareas",
        element: (
          <RequireAuth permission="tareas:gestionar">
            <Suspense fallback={<PageFallback />}>
              <TareasPage />
            </Suspense>
          </RequireAuth>
        ),
      },
      {
        path: "/coordinacion/monitor",
        element: (
          <RequireAuth permission="atrasados:ver">
            <Suspense fallback={<PageFallback />}>
              <MonitorCoordinacionPage />
            </Suspense>
          </RequireAuth>
        ),
      },
      {
        path: "/coordinacion/encuentros",
        element: (
          <RequireAuth permission="encuentros:gestionar">
            <Suspense fallback={<PageFallback />}>
              <EncuentrosAdminPage />
            </Suspense>
          </RequireAuth>
        ),
      },
      {
        path: "/coordinacion/coloquios",
        element: (
          <RequireAuth permission="coloquios:gestionar">
            <Suspense fallback={<PageFallback />}>
              <ColoquiosPage />
            </Suspense>
          </RequireAuth>
        ),
      },
      // Finanzas routes
      {
        path: "/liquidaciones",
        element: (
          <RequireAuth permission="liquidaciones:operar">
            <Suspense fallback={<PageFallback />}>
              <LiquidacionesPage />
            </Suspense>
          </RequireAuth>
        ),
      },
      {
        path: "/liquidaciones/grilla",
        element: (
          <RequireAuth permission="liquidaciones:operar">
            <Suspense fallback={<PageFallback />}>
              <GrillaSalarialPage />
            </Suspense>
          </RequireAuth>
        ),
      },
      {
        path: "/liquidaciones/facturas",
        element: (
          <RequireAuth permission="facturas:gestionar">
            <Suspense fallback={<PageFallback />}>
              <FacturasPage />
            </Suspense>
          </RequireAuth>
        ),
      },
      {
        path: "/liquidaciones/historial",
        element: (
          <RequireAuth permission="liquidaciones:operar">
            <Suspense fallback={<PageFallback />}>
              <HistorialPage />
            </Suspense>
          </RequireAuth>
        ),
      },
      // Admin routes
      {
        path: "/admin/carreras",
        element: (
          <RequireAuth permission="estructura:gestionar">
            <Suspense fallback={<PageFallback />}>
              <CarrerasPage />
            </Suspense>
          </RequireAuth>
        ),
      },
      {
        path: "/admin/cohortes",
        element: (
          <RequireAuth permission="estructura:gestionar">
            <Suspense fallback={<PageFallback />}>
              <CohortesPage />
            </Suspense>
          </RequireAuth>
        ),
      },
      {
        path: "/admin/materias",
        element: (
          <RequireAuth permission="estructura:gestionar">
            <Suspense fallback={<PageFallback />}>
              <MateriasPage />
            </Suspense>
          </RequireAuth>
        ),
      },
      {
        path: "/admin/usuarios",
        element: (
          <RequireAuth permission="usuarios:gestionar">
            <Suspense fallback={<PageFallback />}>
              <UsuariosPage />
            </Suspense>
          </RequireAuth>
        ),
      },
      {
        path: "/admin/auditoria",
        element: (
          <RequireAuth permission="auditoria:ver">
            <Suspense fallback={<PageFallback />}>
              <AuditoriaPage />
            </Suspense>
          </RequireAuth>
        ),
      },
      {
        path: "/admin/programas",
        element: (
          <RequireAuth permission="estructura:gestionar">
            <Suspense fallback={<PageFallback />}>
              <ProgramasPage />
            </Suspense>
          </RequireAuth>
        ),
      },
      {
        path: "/admin/fechas-academicas",
        element: (
          <RequireAuth permission="estructura:gestionar">
            <Suspense fallback={<PageFallback />}>
              <FechasAcademicasPage />
            </Suspense>
          </RequireAuth>
        ),
      },
      // Padron routes
      {
        path: "/padron/importar",
        element: (
          <RequireAuth permission="padron:cargar">
            <Suspense fallback={<PageFallback />}>
              <PadronImportPage />
            </Suspense>
          </RequireAuth>
        ),
      },
      // Comision hub
      {
        path: "/comision",
        element: (
          <RequireAuth permission="atrasados:ver">
            <Suspense fallback={<PageFallback />}>
              <ComisionHubPage />
            </Suspense>
          </RequireAuth>
        ),
      },
      // Comision routes
      {
        path: "/comision/:materiaId/importar",
        element: (
          <RequireAuth permission="calificaciones:importar">
            <Suspense fallback={<PageFallback />}>
              <ImportarCalificacionesPage />
            </Suspense>
          </RequireAuth>
        ),
      },
      {
        path: "/comision/:cohorteId/:materiaId/atrasados",
        element: (
          <RequireAuth permission="atrasados:ver">
            <Suspense fallback={<PageFallback />}>
              <TablaAtrasadosPage />
            </Suspense>
          </RequireAuth>
        ),
      },
      {
        path: "/comision/:materiaId/comunicar",
        element: (
          <RequireAuth permission="comunicacion:enviar">
            <Suspense fallback={<PageFallback />}>
              <ComunicarAtrasadosPage />
            </Suspense>
          </RequireAuth>
        ),
      },
      {
        path: "/comision/:cohorteId/:materiaId/monitor",
        element: (
          <RequireAuth permission="atrasados:ver">
            <Suspense fallback={<PageFallback />}>
              <MonitorSeguimientoPage />
            </Suspense>
          </RequireAuth>
        ),
      },
      {
        path: "/comision/:materiaId/umbral",
        element: (
          <RequireAuth permission="calificaciones:importar">
            <Suspense fallback={<PageFallback />}>
              <ConfigUmbralPage />
            </Suspense>
          </RequireAuth>
        ),
      },
      {
        path: "/comision/:cohorteId/:materiaId/ranking",
        element: (
          <RequireAuth permission="atrasados:ver">
            <Suspense fallback={<PageFallback />}>
              <RankingPage />
            </Suspense>
          </RequireAuth>
        ),
      },
      {
        path: "/comision/:cohorteId/:materiaId/notas-finales",
        element: (
          <RequireAuth permission="atrasados:ver">
            <Suspense fallback={<PageFallback />}>
              <NotasFinalesPage />
            </Suspense>
          </RequireAuth>
        ),
      },
    ],
  },
];

export const router = createBrowserRouter(routes);
