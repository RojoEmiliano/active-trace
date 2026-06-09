/**
 * features/dashboard/pages/DashboardPage.tsx — Home dashboard placeholder.
 *
 * This is a minimal shell — future changes will populate this with real content.
 */
import { useSession } from "@/features/auth/hooks/useSession";

export function DashboardPage() {
  const { user } = useSession();

  return (
    <div>
      <h1 className="text-2xl font-bold text-neutral-800 mb-2">
        Bienvenido{user?.nombre ? `, ${user.nombre}` : ""}
      </h1>
      <p className="text-neutral-500 text-sm">
        Seleccioná un módulo del menú lateral para comenzar.
      </p>
    </div>
  );
}
