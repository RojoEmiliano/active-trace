/**
 * app/menuConfig.ts — Menu item configuration grouped by section.
 *
 * Design D-05: menu is filtered by permissions at render time.
 * Groups with no visible items are not rendered.
 */

export interface MenuItem {
  label: string;
  icon: string;
  path: string;
  requiredPermission?: string;
}

export interface MenuGroup {
  label: string;
  items: MenuItem[];
}

export const MENU_GROUPS: MenuGroup[] = [
  {
    label: "General",
    items: [
      { label: "Mi Perfil", icon: "👤", path: "/perfil" },
      { label: "Inbox", icon: "✉️", path: "/inbox" },
    ],
  },
  {
    label: "Docencia",
    items: [
      {
        label: "Guardias",
        icon: "🛡️",
        path: "/guardias",
        requiredPermission: "guardias:registrar",
      },
      {
        label: "Mis Equipos",
        icon: "📋",
        path: "/mis-equipos",
        requiredPermission: "equipos:ver-propios",
      },
      {
        label: "Mis Avisos",
        icon: "🔔",
        path: "/mis-avisos",
        requiredPermission: "coloquios:reservar",
      },
      {
        label: "Mis Notas",
        icon: "🎯",
        path: "/mis-notas",
        requiredPermission: "coloquios:reservar",
      },
      {
        label: "Mis Coloquios",
        icon: "📝",
        path: "/mis-coloquios",
        requiredPermission: "coloquios:reservar",
      },
      {
        label: "Mis Comisiones",
        icon: "📚",
        path: "/comision",
        requiredPermission: "atrasados:ver",
      },
    ],
  },
  {
    label: "Coordinación",
    items: [
      {
        label: "Equipos",
        icon: "🎓",
        path: "/coordinacion/equipos",
        requiredPermission: "equipos:asignar",
      },
      {
        label: "Coloquios",
        icon: "🗒️",
        path: "/coordinacion/coloquios",
        requiredPermission: "coloquios:gestionar",
      },
      {
        label: "Avisos",
        icon: "📢",
        path: "/coordinacion/avisos",
        requiredPermission: "avisos:publicar",
      },
      {
        label: "Tareas",
        icon: "✅",
        path: "/coordinacion/tareas",
        requiredPermission: "tareas:gestionar",
      },
      {
        label: "Encuentros",
        icon: "🤝",
        path: "/coordinacion/encuentros",
        requiredPermission: "encuentros:gestionar",
      },
      {
        label: "Monitor",
        icon: "📡",
        path: "/coordinacion/monitor",
        requiredPermission: "atrasados:ver",
      },
    ],
  },
  {
    label: "Finanzas",
    items: [
      {
        label: "Liquidaciones",
        icon: "💰",
        path: "/liquidaciones",
        requiredPermission: "liquidaciones:operar",
      },
    ],
  },
  {
    label: "Estructura Académica",
    items: [
      {
        label: "Carreras",
        icon: "🏫",
        path: "/admin/carreras",
        requiredPermission: "estructura:gestionar",
      },
      {
        label: "Cohortes",
        icon: "🗓️",
        path: "/admin/cohortes",
        requiredPermission: "estructura:gestionar",
      },
      {
        label: "Materias",
        icon: "📖",
        path: "/admin/materias",
        requiredPermission: "estructura:gestionar",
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
    ],
  },
  {
    label: "Administración",
    items: [
      {
        label: "Padrón",
        icon: "📥",
        path: "/padron/importar",
        requiredPermission: "padron:cargar",
      },
      {
        label: "Usuarios",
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
    ],
  },
];
