/**
 * shared/components/Sidebar.tsx — Collapsible sidebar with permission-filtered groups.
 *
 * Design D-05: items not accessible to the user are absent from the DOM.
 * Collapsed state persists in localStorage. Groups with no visible items are hidden.
 */
import { useState } from "react";
import { NavLink } from "react-router-dom";
import { useSession } from "@/features/auth/hooks/useSession";
import { MENU_GROUPS } from "@/app/menuConfig";

export function Sidebar() {
  const { permissions, user } = useSession();
  const [collapsed, setCollapsed] = useState(
    () => localStorage.getItem("sidebar-collapsed") === "true"
  );

  function toggle() {
    setCollapsed((prev) => {
      const next = !prev;
      localStorage.setItem("sidebar-collapsed", String(next));
      return next;
    });
  }

  const visibleGroups = MENU_GROUPS.map((group) => ({
    ...group,
    items: group.items.filter(
      (item) => !item.requiredPermission || permissions.includes(item.requiredPermission)
    ),
  })).filter((group) => group.items.length > 0);

  return (
    <aside
      className={`${
        collapsed ? "w-16" : "w-64"
      } min-h-screen bg-brand-800 text-white flex flex-col transition-all duration-200 shrink-0`}
    >
      {/* Header */}
      <div
        className={`h-14 border-b border-brand-600 flex items-center shrink-0 ${
          collapsed ? "justify-center px-2" : "justify-between px-4"
        }`}
      >
        {!collapsed && (
          <span className="text-sm font-semibold tracking-tight truncate">
            activia-trace
          </span>
        )}
        <button
          onClick={toggle}
          title={collapsed ? "Expandir menú" : "Colapsar menú"}
          className="p-1.5 rounded-md text-brand-300 hover:bg-brand-700 hover:text-white transition-colors text-sm leading-none"
        >
          {collapsed ? "▶" : "◀"}
        </button>
      </div>

      {/* Nav */}
      <nav className="flex-1 overflow-y-auto py-3">
        {visibleGroups.map((group, gi) => (
          <div key={group.label} className={gi > 0 ? "mt-4" : ""}>
            {/* Section title — hidden when collapsed */}
            {!collapsed ? (
              <p className="px-4 mb-1 text-[10px] font-semibold uppercase tracking-widest text-brand-400 truncate">
                {group.label}
              </p>
            ) : (
              gi > 0 && <div className="mx-3 mb-2 border-t border-brand-700" />
            )}

            <ul className={`space-y-0.5 ${collapsed ? "px-2" : "px-3"}`}>
              {group.items.map((item) => (
                <li key={item.path}>
                  <NavLink
                    to={item.path}
                    title={collapsed ? item.label : undefined}
                    className={({ isActive }) =>
                      `flex items-center gap-2.5 px-2 py-2 rounded-md text-sm font-medium transition-colors ${
                        collapsed ? "justify-center" : ""
                      } ${
                        isActive
                          ? "bg-brand-600 text-white"
                          : "text-brand-200 hover:bg-brand-700 hover:text-white"
                      }`
                    }
                  >
                    <span className="text-base leading-none shrink-0">{item.icon}</span>
                    {!collapsed && (
                      <span className="truncate">{item.label}</span>
                    )}
                  </NavLink>
                </li>
              ))}
            </ul>
          </div>
        ))}

        {visibleGroups.length === 0 && !collapsed && (
          <p className="px-4 py-3 text-brand-300 text-sm">Sin módulos disponibles</p>
        )}
      </nav>

      {/* User footer */}
      {user && (
        <div
          className={`border-t border-brand-600 py-3 shrink-0 ${
            collapsed ? "px-2 flex justify-center" : "px-4"
          }`}
          title={collapsed ? `${user.nombre ?? user.email} · ${user.roles[0] ?? ""}` : undefined}
        >
          {collapsed ? (
            <span className="text-base leading-none">👤</span>
          ) : (
            <>
              <p className="text-sm font-medium text-white truncate">
                {user.nombre ?? user.email}
              </p>
              {user.roles[0] && (
                <p className="text-[11px] text-brand-400 uppercase tracking-wide mt-0.5 truncate">
                  {user.roles[0]}
                </p>
              )}
            </>
          )}
        </div>
      )}
    </aside>
  );
}
