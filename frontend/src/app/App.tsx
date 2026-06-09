/**
 * app/App.tsx — Application root: providers + router.
 *
 * Tree structure:
 *   <QueryClientProvider>        — TanStack Query server state
 *     <SessionProvider>          — Auth session context (D-03)
 *       <RouterProvider>         — React Router DOM
 */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { RouterProvider } from "react-router-dom";
import { SessionProvider } from "@/features/auth/components/SessionProvider";
import { router } from "./router";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      staleTime: 1000 * 60 * 5, // 5 minutes
    },
  },
});

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <SessionProvider>
        <RouterProvider router={router} />
      </SessionProvider>
    </QueryClientProvider>
  );
}
