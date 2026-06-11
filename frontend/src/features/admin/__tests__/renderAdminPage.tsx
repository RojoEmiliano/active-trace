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

const ADMIN_USER: UserProfile = {
  id: "00000000-0000-0000-0000-000000000020",
  email: "admin@test.com",
  nombre: "Admin Test",
  roles: ["admin"],
  permissions: [
    "usuarios:ver",
    "usuarios:gestionar",
    "auditoria:ver",
    "liquidaciones:ver",
    "liquidaciones:configurar-salarios",
  ],
};

const SESSION_VALUE: SessionContextType = {
  user: ADMIN_USER,
  permissions: ADMIN_USER.permissions,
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

export function renderAdminPage(
  Component: () => ReactNode,
  { path = "admin/usuarios", ...rest }: Options = {}
) {
  const queryClient = createTestQueryClient();
  const initialPath = `/${path}`;

  return render(
    <QueryClientProvider client={queryClient}>
      <SessionContext.Provider value={SESSION_VALUE}>
        <MemoryRouter initialEntries={[initialPath]}>
          <Routes>
            <Route path="/admin/:section" element={<Component />} />
            <Route path="/:section/:subsection" element={<Component />} />
          </Routes>
        </MemoryRouter>
      </SessionContext.Provider>
    </QueryClientProvider>,
    rest
  );
}
