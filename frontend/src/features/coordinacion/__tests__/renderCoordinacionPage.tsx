/**
 * __tests__/renderCoordinacionPage.tsx
 *
 * Helper to render a coordinacion page component under a simple route with
 * a COORDINADOR session so all permission guards pass.
 */
import { type ReactNode } from "react";
import { render, type RenderOptions } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { SessionContext } from "@/features/auth/hooks/useSession";
import type { SessionContextType, UserProfile } from "@/features/auth/types";

function createTestQueryClient() {
  return new QueryClient({
    defaultOptions: {
      queries: { retry: false },
      mutations: { retry: false },
    },
  });
}

const COORDINADOR_USER: UserProfile = {
  id: "00000000-0000-0000-0000-000000000002",
  email: "coord@test.com",
  nombre: "Coordinador Test",
  roles: ["coordinador"],
  permissions: [
    "equipos:asignar",
    "avisos:publicar",
    "tareas:gestionar",
    "encuentros:ver",
    "encuentros:gestionar",
    "coloquios:gestionar",
    "analisis:ver",
    "auditoria:ver",
  ],
};

const SESSION_VALUE: SessionContextType = {
  user: COORDINADOR_USER,
  permissions: COORDINADOR_USER.permissions,
  isAuthenticated: true,
  isLoading: false,
  login: async () => ({ success: true as const }),
  logout: async () => {},
  completeMfa: async () => {},
  setTokens: () => {},
};

interface Options extends Omit<RenderOptions, "wrapper"> {
  path?: string;
}

/**
 * Renders a coordinacion page under `/coordinacion/:section` with COORDINADOR session.
 */
export function renderCoordinacionPage(
  Component: () => ReactNode,
  { path = "equipos", ...rest }: Options = {}
) {
  const queryClient = createTestQueryClient();
  const initialPath = `/coordinacion/${path}`;

  return render(
    <QueryClientProvider client={queryClient}>
      <SessionContext.Provider value={SESSION_VALUE}>
        <MemoryRouter initialEntries={[initialPath]}>
          <Routes>
            <Route path="/coordinacion/:section" element={<Component />} />
            <Route path="/coordinacion/:section/:subsection" element={<Component />} />
          </Routes>
        </MemoryRouter>
      </SessionContext.Provider>
    </QueryClientProvider>,
    rest
  );
}
