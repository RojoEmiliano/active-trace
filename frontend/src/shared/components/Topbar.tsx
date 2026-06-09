/**
 * shared/components/Topbar.tsx — Top navigation bar with user info + logout.
 */
import { useSession } from "@/features/auth/hooks/useSession";
import { useNavigate } from "react-router-dom";

export function Topbar() {
  const { user, logout } = useSession();
  const navigate = useNavigate();

  const handleLogout = async () => {
    await logout();
    navigate("/login", { replace: true });
  };

  const displayName = user?.nombre ?? user?.email ?? "Usuario";
  const primaryRole = user?.roles[0] ?? "";

  return (
    <header className="h-14 bg-white border-b border-neutral-200 flex items-center justify-between px-6">
      <div className="flex-1" />
      <div className="flex items-center gap-4">
        <div className="text-right">
          <p className="text-sm font-medium text-neutral-800">{displayName}</p>
          {primaryRole && (
            <p className="text-xs text-neutral-500">{primaryRole}</p>
          )}
        </div>
        <button
          onClick={handleLogout}
          className="text-sm text-neutral-600 hover:text-danger-600 transition-colors px-3 py-1 rounded-md hover:bg-neutral-100"
          type="button"
        >
          Cerrar sesión
        </button>
      </div>
    </header>
  );
}
