/**
 * app/menuConfig.ts — Menu item configuration.
 *
 * Design D-05: menu is a data array filtered by permissions at render time.
 * Adding a new module = adding one entry here, no component changes needed.
 */

export interface MenuItem {
  label: string;
  icon: string;
  path: string;
  requiredPermission: string;
}

export const MENU_ITEMS: MenuItem[] = [
  {
    label: "Mi Comisión",
    icon: "📋",
    path: "/comision",
    requiredPermission: "analisis:ver",
  },
  {
    label: "Alumnos",
    icon: "👥",
    path: "/alumnos",
    requiredPermission: "alumnos:ver",
  },
  {
    label: "Materias",
    icon: "📚",
    path: "/materias",
    requiredPermission: "materias:ver",
  },
  {
    label: "Comisiones",
    icon: "🏫",
    path: "/comisiones",
    requiredPermission: "comisiones:ver",
  },
  {
    label: "Comunicaciones",
    icon: "✉️",
    path: "/comunicaciones",
    requiredPermission: "comunicacion:ver",
  },
  {
    label: "Equipos",
    icon: "👨‍🏫",
    path: "/equipos",
    requiredPermission: "equipos:ver",
  },
  {
    label: "Coordinación",
    icon: "🎓",
    path: "/coordinacion/equipos",
    requiredPermission: "equipos:asignar",
  },
  {
    label: "Liquidaciones",
    icon: "💰",
    path: "/liquidaciones",
    requiredPermission: "liquidaciones:ver",
  },
  {
    label: "Administración",
    icon: "⚙️",
    path: "/admin",
    requiredPermission: "usuarios:ver",
  },
];
