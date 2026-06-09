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

// Comision module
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
        path: "/comision/:materiaId/atrasados",
        element: (
          <RequireAuth permission="analisis:ver">
            <Suspense fallback={<PageFallback />}>
              <TablaAtrasadosPage />
            </Suspense>
          </RequireAuth>
        ),
      },
      {
        path: "/comision/:materiaId/comunicar",
        element: (
          <RequireAuth permission="comunicaciones:enviar">
            <Suspense fallback={<PageFallback />}>
              <ComunicarAtrasadosPage />
            </Suspense>
          </RequireAuth>
        ),
      },
      {
        path: "/comision/:materiaId/monitor",
        element: (
          <RequireAuth permission="analisis:ver">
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
    ],
  },
];

export const router = createBrowserRouter(routes);
