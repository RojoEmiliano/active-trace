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
  requiredPermission?: string;
}

export const MENU_ITEMS: MenuItem[] = [
  {
    label: "Guardias",
    icon: "🛡️",
    path: "/guardias",
    requiredPermission: "guardias:registrar",
  },
  {
    label: "Mi Perfil",
    icon: "👤",
    path: "/perfil",
  },
  {
    label: "Inbox",
    icon: "✉️",
    path: "/inbox",
  },
  {
    label: "Mis Equipos",
    icon: "📋",
    path: "/mis-equipos",
    requiredPermission: "equipos:ver-propios",
  },
  {
    label: "Mis Coloquios",
    icon: "📝",
    path: "/mis-coloquios",
    requiredPermission: "coloquios:reservar",
  },
  {
    label: "Padrón",
    icon: "📥",
    path: "/padron/importar",
    requiredPermission: "padron:cargar",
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
    requiredPermission: "liquidaciones:operar",
  },
  {
    label: "Programas",
    icon: "📄",
    path: "/admin/programas",
    requiredPermission: "estructura:gestionar",
  },
  {
    label: "Fechas Académicas",
    icon: "📅",
    path: "/admin/fechas-academicas",
    requiredPermission: "estructura:gestionar",
  },
  {
    label: "Administración",
    icon: "⚙️",
    path: "/admin/usuarios",
    requiredPermission: "usuarios:gestionar",
  },
  {
    label: "Auditoría",
    icon: "📊",
    path: "/admin/auditoria",
    requiredPermission: "auditoria:ver",
  },
  {
    label: "Ranking",
    icon: "🏆",
    path: "/comision",
    requiredPermission: "atrasados:ver",
  },
  {
    label: "Notas Finales",
    icon: "📋",
    path: "/comision",
    requiredPermission: "atrasados:ver",
  },
];
