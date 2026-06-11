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

const FINANZAS_USER: UserProfile = {
  id: "00000000-0000-0000-0000-000000000010",
  email: "finanzas@test.com",
  nombre: "Finanzas Test",
  roles: ["finanzas"],
  permissions: [
    "liquidaciones:ver",
    "liquidaciones:calcular",
    "liquidaciones:cerrar",
    "liquidaciones:configurar-salarios",
    "facturas:ver",
    "facturas:gestionar",
    "auditoria:ver",
  ],
};

const SESSION_VALUE: SessionContextType = {
  user: FINANZAS_USER,
  permissions: FINANZAS_USER.permissions,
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

export function renderFinanzasPage(
  Component: () => ReactNode,
  { path = "liquidaciones", ...rest }: Options = {}
) {
  const queryClient = createTestQueryClient();
  const initialPath = `/${path}`;

  return render(
    <QueryClientProvider client={queryClient}>
      <SessionContext.Provider value={SESSION_VALUE}>
        <MemoryRouter initialEntries={[initialPath]}>
          <Routes>
            <Route path="/:section" element={<Component />} />
            <Route path="/:section/:subsection" element={<Component />} />
          </Routes>
        </MemoryRouter>
      </SessionContext.Provider>
    </QueryClientProvider>,
    rest
  );
}
