/**
 * shared/components/RequireAuth.tsx — Route guard for authentication and RBAC.
 *
 * Design D-04: Component wrapper that checks session + optional permission.
 *
 * Usage:
 *   <RequireAuth>            — requires only an active session
 *   <RequireAuth permission="alumnos:ver">  — requires session + specific permission
 */
import { type ReactNode } from "react";
import { Navigate, useLocation } from "react-router-dom";
import { useSession } from "@/features/auth/hooks/useSession";

interface Props {
  children: ReactNode;
  permission?: string;
}

export function RequireAuth({ children, permission }: Props) {
  const { isAuthenticated, isLoading, permissions } = useSession();
  const location = useLocation();

  if (isLoading) {
    return (
      <div className="flex items-center justify-center min-h-screen">
        <span className="text-neutral-500">Cargando...</span>
      </div>
    );
  }

  if (!isAuthenticated) {
    return (
      <Navigate
        to={`/login?redirect=${encodeURIComponent(location.pathname)}`}
        replace
      />
    );
  }

  if (permission && !permissions.includes(permission)) {
    return <Navigate to="/forbidden" replace />;
  }

  return <>{children}</>;
}
