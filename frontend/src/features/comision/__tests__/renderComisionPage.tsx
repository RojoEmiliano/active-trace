/**
 * __tests__/renderComisionPage.tsx
 *
 * Helper to render a comision page component under a route that provides
 * the `:materiaId` param via Routes + Route so useParams() works correctly.
 */
import { type ReactNode } from "react";
import { render, type RenderOptions } from "@testing-library/react";
import { QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter, Route, Routes, type MemoryRouterProps } from "react-router-dom";
import { SessionContext } from "@/features/auth/hooks/useSession";
import type { SessionContextType, UserProfile } from "@/features/auth/types";
import { createTestQueryClient } from "@/tests/utils";

const PROFESSOR_USER: UserProfile = {
  id: "00000000-0000-0000-0000-000000000001",
  email: "prof@test.com",
  nombre: "Profesor Test",
  roles: ["docente"],
  permissions: [
    "calificaciones:importar",
    "atrasados:ver",
    "comunicacion:enviar",
  ],
};

const SESSION_VALUE: SessionContextType = {
  user: PROFESSOR_USER,
  permissions: PROFESSOR_USER.permissions,
  isAuthenticated: true,
  isLoading: false,
  login: async () => ({ success: true as const }),
  logout: async () => {},
  completeMfa: async () => {},
  setTokens: () => {},
};

interface Options extends Omit<RenderOptions, "wrapper"> {
  materiaId?: string;
  /** Set it for the pages whose real route is /comision/:cohorteId/:materiaId/… */
  cohorteId?: string;
  path?: string;
  locationState?: unknown;
}

/**
 * Renders a comision page component inside a Routes tree with the
 * /comision/:materiaId/:section pattern so useParams() resolves correctly.
 */
export function renderComisionPage(
  Component: () => ReactNode,
  { materiaId = "m1", cohorteId, path = "importar", locationState, ...rest }: Options = {}
) {
  const queryClient = createTestQueryClient();
  const initialPath = cohorteId
    ? `/comision/${cohorteId}/${materiaId}/${path}`
    : `/comision/${materiaId}/${path}`;

  const initialEntries: MemoryRouterProps["initialEntries"] = locationState
    ? [{ pathname: initialPath, state: locationState }]
    : [initialPath];

  return render(
    <QueryClientProvider client={queryClient}>
      <SessionContext.Provider value={SESSION_VALUE}>
        <MemoryRouter initialEntries={initialEntries}>
          <Routes>
            <Route
              path="/comision/:materiaId/:section"
              element={<Component />}
            />
            <Route
              path="/comision/:cohorteId/:materiaId/:section"
              element={<Component />}
            />
          </Routes>
        </MemoryRouter>
      </SessionContext.Provider>
    </QueryClientProvider>,
    rest
  );
}
