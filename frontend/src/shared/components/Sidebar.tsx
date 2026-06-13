/**
 * shared/components/Sidebar.tsx — Menu sidebar filtered by user permissions.
 *
 * Design D-05: items not accessible to the user are absent from the DOM,
 * not just hidden with CSS.
 */
import { NavLink } from "react-router-dom";
import { useSession } from "@/features/auth/hooks/useSession";
import { MENU_ITEMS } from "@/app/menuConfig";

export function Sidebar() {
  const { permissions } = useSession();

  const visibleItems = MENU_ITEMS.filter(
    (item) => !item.requiredPermission || permissions.includes(item.requiredPermission)
  );

  return (
    <aside className="w-64 min-h-screen bg-brand-800 text-white flex flex-col">
      <div className="px-6 py-5 border-b border-brand-600">
        <span className="text-lg font-semibold tracking-tight">activia-trace</span>
      </div>
      <nav className="flex-1 py-4">
        <ul className="space-y-1 px-3">
          {visibleItems.map((item) => (
            <li key={item.path}>
              <NavLink
                to={item.path}
                className={({ isActive }) =>
                  `flex items-center gap-3 px-3 py-2 rounded-md text-sm font-medium transition-colors ${
                    isActive
                      ? "bg-brand-600 text-white"
                      : "text-brand-200 hover:bg-brand-700 hover:text-white"
                  }`
                }
              >
                <span aria-hidden="true">{item.icon}</span>
                {item.label}
              </NavLink>
            </li>
          ))}
        </ul>
        {visibleItems.length === 0 && (
          <p className="px-6 py-3 text-brand-300 text-sm">Sin módulos disponibles</p>
        )}
      </nav>
    </aside>
  );
}
