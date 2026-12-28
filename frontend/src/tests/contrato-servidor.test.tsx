/**
 * What each form sends must be what the API accepts.
 *
 * The API schemas use extra="forbid" and exact enum values, so these tests check
 * the request body itself instead of a permissive mock.
 */
import type { ReactNode } from "react";
import { describe, it, expect } from "vitest";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import { http, HttpResponse } from "msw";
import { server } from "@/tests/mocks/server";
import { createTestQueryClient } from "@/tests/utils";
import { CarrerasPage } from "@/features/admin/pages/CarrerasPage";
import { CohortesPage } from "@/features/admin/pages/CohortesPage";
import { MateriasPage } from "@/features/admin/pages/MateriasPage";
import { AuditoriaPage } from "@/features/admin/pages/AuditoriaPage";
import { AvisosPage } from "@/features/coordinacion/avisos/pages/AvisosPage";
import { ColoquiosPage } from "@/features/coordinacion/coloquios/pages/ColoquiosPage";
import { TareasPage } from "@/features/coordinacion/tareas/pages/TareasPage";
import { AsignacionMasivaPage } from "@/features/coordinacion/equipos/pages/AsignacionMasivaPage";
import { ClonarEquipoPage } from "@/features/coordinacion/equipos/pages/ClonarEquipoPage";
import { GrillaSalarialPage } from "@/features/finanzas/pages/GrillaSalarialPage";
import { renderComisionPage } from "@/features/comision/__tests__/renderComisionPage";
import { ComunicarAtrasadosPage } from "@/features/comision/pages/ComunicarAtrasadosPage";
import { ImportarCalificacionesPage } from "@/features/comision/pages/ImportarCalificacionesPage";

const API = "http://localhost:8000";
type Body = Record<string, unknown>;

function abrir(page: ReactNode) {
  render(
    <QueryClientProvider client={createTestQueryClient()}>
      <MemoryRouter>{page}</MemoryRouter>
    </QueryClientProvider>
  );
  return userEvent.setup();
}

/** Records the bodies sent to an endpoint. */
function capturar(method: "post" | "patch" | "put", path: string) {
  const enviados: Body[] = [];
  server.use(
    http[method](`${API}${path}`, async ({ request }) => {
      enviados.push((await request.json()) as Body);
      return HttpResponse.json({}, { status: method === "post" ? 201 : 200 });
    })
  );
  return enviados;
}

const responder = (path: string, data: object) =>
  server.use(http.get(`${API}${path}`, () => HttpResponse.json(data)));

const stamps = { tenant_id: "t1", created_at: "2026-01-01T00:00:00Z", updated_at: "2026-01-01T00:00:00Z" };
const carrera = { id: "car1", codigo: "TUP", nombre: "Tecnicatura", estado: "Activa", ...stamps };
const cohorte = { id: "co1", carrera_id: "car1", nombre: "2026-S1", anio: 2026, vig_desde: "2026-03-01", vig_hasta: null, estado: "Activa", ...stamps };
const usuario = { id: "u1", email: "ana@utn.edu", nombre: "Ana", apellidos: "Ruiz", estado: "activo", facturador: false, created_at: stamps.created_at };

describe("Carreras", () => {
  it("creates without estado, which the API does not accept on create", async () => {
    const enviados = capturar("post", "/api/v1/admin/carreras");
    const user = abrir(<CarrerasPage />);
    await user.click(screen.getByRole("button", { name: "Nueva carrera" }));
    await user.type(screen.getByLabelText("Código"), "LIC");
    await user.type(screen.getByLabelText("Nombre"), "Licenciatura");
    await user.click(screen.getByRole("button", { name: "Guardar" }));
    await waitFor(() => expect(enviados).toEqual([{ codigo: "LIC", nombre: "Licenciatura" }]));
  });

  it("offers Desactivar for an active carrera and sends Inactiva", async () => {
    responder("/api/v1/admin/carreras", [carrera]);
    const enviados = capturar("patch", "/api/v1/admin/carreras/:id");
    const user = abrir(<CarrerasPage />);
    await user.click(await screen.findByRole("button", { name: "Desactivar" }));
    await waitFor(() => expect(enviados).toEqual([{ estado: "Inactiva" }]));
  });

  it("saves an edited carrera", async () => {
    responder("/api/v1/admin/carreras", [carrera]);
    const enviados = capturar("patch", "/api/v1/admin/carreras/:id");
    const user = abrir(<CarrerasPage />);
    await user.click(await screen.findByRole("button", { name: "Editar" }));
    await user.click(screen.getByRole("button", { name: "Guardar" }));
    await waitFor(() => expect(enviados).toEqual([{ codigo: "TUP", nombre: "Tecnicatura", estado: "Activa" }]));
  });

  it("says so when the API rejects the data", async () => {
    server.use(http.post(`${API}/api/v1/admin/carreras`, () => HttpResponse.json({ detail: "Ya existe una carrera con ese código" }, { status: 409 })));
    const user = abrir(<CarrerasPage />);
    await user.click(screen.getByRole("button", { name: "Nueva carrera" }));
    await user.type(screen.getByLabelText("Código"), "TUP");
    await user.type(screen.getByLabelText("Nombre"), "Otra");
    await user.click(screen.getByRole("button", { name: "Guardar" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Ya existe una carrera con ese código");
  });
});

describe("Cohortes", () => {
  it("leaves out an empty end date and estado on create", async () => {
    responder("/api/v1/admin/carreras", [carrera]);
    const enviados = capturar("post", "/api/v1/admin/cohortes");
    const user = abrir(<CohortesPage />);
    await user.click(screen.getByRole("button", { name: "Nueva cohorte" }));
    await screen.findByRole("option", { name: "Tecnicatura" });
    await user.selectOptions(screen.getByLabelText("Carrera"), "car1");
    await user.type(screen.getByLabelText("Nombre"), "2027-S1");
    await user.type(screen.getByLabelText("Vigencia desde"), "2027-03-01");
    await user.click(screen.getByRole("button", { name: "Guardar" }));
    await waitFor(() => expect(enviados).toHaveLength(1));
    expect(enviados[0]).toEqual({ carrera_id: "car1", nombre: "2027-S1", anio: new Date().getFullYear(), vig_desde: "2027-03-01" });
  });

  it("does not send carrera_id on edit and clears the end date with null", async () => {
    responder("/api/v1/admin/carreras", [carrera]);
    responder("/api/v1/admin/cohortes", [cohorte]);
    const enviados = capturar("patch", "/api/v1/admin/cohortes/:id");
    const user = abrir(<CohortesPage />);
    await user.click(await screen.findByRole("button", { name: "Editar" }));
    await user.click(screen.getByRole("button", { name: "Guardar" }));
    await waitFor(() => expect(enviados).toEqual([{ nombre: "2026-S1", anio: 2026, vig_desde: "2026-03-01", vig_hasta: null, estado: "Activa" }]));
  });
});

it("Materias: creates without estado", async () => {
  const enviados = capturar("post", "/api/v1/admin/materias");
  const user = abrir(<MateriasPage />);
  await user.click(screen.getByRole("button", { name: "Nueva materia" }));
  await user.type(screen.getByLabelText("Código"), "SO");
  await user.type(screen.getByLabelText("Nombre"), "Sistemas Operativos");
  await user.click(screen.getByRole("button", { name: "Guardar" }));
  await waitFor(() => expect(enviados).toEqual([{ codigo: "SO", nombre: "Sistemas Operativos" }]));
});

it("Auditoría: an event without detail shows a dash, not 'null'", async () => {
  responder("/api/v1/auditoria/log", { total: 1, items: [{ id: "a1", tenant_id: "t1", actor_id: "u1", impersonado_id: null, materia_id: null, accion: "AUTH_LOGIN", detalle: null, filas_afectadas: 0, ip: null, user_agent: null, fecha_hora: "2026-01-01T00:00:00Z" }] });
  abrir(<AuditoriaPage />);
  expect(await screen.findByText("AUTH_LOGIN")).toBeInTheDocument();
  expect(screen.queryByText("null")).not.toBeInTheDocument();
});

describe("Avisos", () => {
  async function completar(user: ReturnType<typeof userEvent.setup>) {
    await user.click(screen.getByRole("button", { name: "Nuevo aviso" }));
    await user.type(screen.getByLabelText("Título"), "Paro");
    await user.type(screen.getByLabelText("Cuerpo"), "No hay clases");
    await user.type(screen.getByLabelText("Inicio"), "2027-03-01T10:00");
  }

  it("uses the API's values for alcance and severidad", async () => {
    const enviados = capturar("post", "/api/v1/avisos/");
    const user = abrir(<AvisosPage />);
    await completar(user);
    await user.selectOptions(screen.getByLabelText("Severidad"), "Crítico");
    await user.click(screen.getByRole("button", { name: "Guardar" }));
    await waitFor(() => expect(enviados).toHaveLength(1));
    expect(enviados[0]).toMatchObject({ alcance: "Global", severidad: "Critico", inicio_en: new Date("2027-03-01T10:00").toISOString() });
  });

  it("asks for the materia when the aviso is for one", async () => {
    responder("/api/v1/admin/materias", [{ id: "m1", codigo: "BD", nombre: "Bases de Datos", estado: "activa", ...stamps }]);
    const enviados = capturar("post", "/api/v1/avisos/");
    const user = abrir(<AvisosPage />);
    await completar(user);
    await user.selectOptions(screen.getByLabelText("Alcance"), "Por materia");
    await user.click(screen.getByRole("button", { name: "Guardar" }));
    expect(await screen.findByText("Seleccioná la materia")).toBeInTheDocument();
    expect(enviados).toHaveLength(0);
    await user.selectOptions(screen.getByLabelText("Materia"), "m1");
    await user.click(screen.getByRole("button", { name: "Guardar" }));
    await waitFor(() => expect(enviados[0]).toMatchObject({ alcance: "PorMateria", materia_id: "m1" }));
  });
});

it("Coloquios: an edit sends only the fields the API lets change", async () => {
  responder("/api/v1/asignaciones/", []);
  responder("/api/v1/coloquios/convocatorias", [{ id: "c1", materia_id: "m1", cohorte_id: "co1", tipo: "Coloquio", instancia: "Final", dias_disponibles: 2, fecha_inicio: "2026-07-01T09:00:00Z", cupos_por_dia: 5, cupos_libres: 10, convocados: 0, reservas_activas: 0, ...stamps }]);
  const enviados = capturar("patch", "/api/v1/coloquios/convocatorias/:id");
  const user = abrir(<ColoquiosPage />);
  await user.click(await screen.findByRole("button", { name: "Editar" }));
  expect(screen.getByLabelText("Fecha de inicio")).toHaveValue("2026-07-01");
  const instancia = screen.getByLabelText("Instancia");
  await user.clear(instancia);
  await user.type(instancia, "Final 2");
  await user.click(screen.getByRole("button", { name: "Guardar" }));
  await waitFor(() => expect(enviados).toEqual([{ instancia: "Final 2", dias_disponibles: 2, cupos_por_dia: 5 }]));
});

describe("Tareas", () => {
  const tarea = { id: "t1", tenant_id: "t1", titulo: "Cargar notas", descripcion: null, asignado_a: "u1", asignado_por: "u2", estado: "Pendiente", materia_id: null, contexto_id: null, created_at: "", updated_at: "", deleted_at: null };

  it("picks the person from a list instead of asking for an ID", async () => {
    responder("/api/v1/admin/usuarios", [usuario]);
    const enviados = capturar("post", "/api/tareas/");
    const user = abrir(<TareasPage />);
    await user.click(screen.getByRole("button", { name: "Nueva tarea" }));
    await screen.findByRole("option", { name: /Ruiz/ });
    await user.type(screen.getByLabelText("Título"), "Cargar notas");
    await user.selectOptions(screen.getByLabelText("Asignar a"), "u1");
    await user.click(screen.getByRole("button", { name: "Crear" }));
    await waitFor(() => expect(enviados).toEqual([{ titulo: "Cargar notas", asignado_a: "u1" }]));
  });

  it("offers only the states the API allows next", async () => {
    responder("/api/v1/admin/usuarios", [usuario]);
    responder("/api/tareas/", { items: [tarea], total: 1, page: 1, page_size: 20 });
    const enviados = capturar("patch", "/api/tareas/:id/estado");
    const user = abrir(<TareasPage />);
    const estado = await screen.findByLabelText("Estado de Cargar notas");
    expect(within(estado).getAllByRole("option").map((o) => o.textContent)).toEqual(["Pendiente", "En progreso", "Cancelada"]);
    expect(await screen.findByText(/Ruiz, Ana/)).toBeInTheDocument();
    await user.selectOptions(estado, "En progreso");
    await waitFor(() => expect(enviados).toEqual([{ estado: "En progreso" }]));
  });
});

describe("Equipos", () => {
  it("Asignación masiva sends the role's id and no empty end date", async () => {
    responder("/api/v1/admin/usuarios", [usuario]);
    responder("/api/v1/rbac/roles", [{ id: "rol-9", nombre: "TUTOR" }, { id: "rol-1", nombre: "ALUMNO" }]);
    const enviados = capturar("post", "/api/v1/equipos/masiva");
    const user = abrir(<AsignacionMasivaPage />);
    await screen.findByRole("option", { name: /Ruiz/ });
    await screen.findByRole("option", { name: "TUTOR" });
    expect(screen.queryByRole("option", { name: "ALUMNO" })).not.toBeInTheDocument();
    await user.selectOptions(screen.getByLabelText("Docentes a asignar"), "u1");
    await user.selectOptions(screen.getByLabelText("Rol"), "TUTOR");
    await user.type(screen.getByLabelText("Vigencia desde"), "2027-03-01");
    await user.click(screen.getByRole("button", { name: "Asignar docentes" }));
    await waitFor(() => expect(enviados).toEqual([{ usuario_ids: ["u1"], rol_id: "rol-9", desde: "2027-03-01" }]));
  });

  it("Clonar equipo picks from lists and takes the carrera from the cohorte", async () => {
    responder("/api/v1/admin/materias", [{ id: "m1", codigo: "BD", nombre: "Bases de Datos", estado: "activa", ...stamps }]);
    responder("/api/v1/admin/cohortes", [cohorte, { ...cohorte, id: "co2", nombre: "2027-S1" }]);
    const enviados = capturar("post", "/api/v1/equipos/clonar");
    const user = abrir(<ClonarEquipoPage />);
    await screen.findAllByRole("option", { name: "2027-S1" });
    await screen.findAllByRole("option", { name: "Bases de Datos" });
    const origen = within(screen.getByRole("group", { name: "Origen" }));
    const destino = within(screen.getByRole("group", { name: "Destino" }));
    await user.selectOptions(origen.getByLabelText("Materia"), "m1");
    await user.selectOptions(origen.getByLabelText("Cohorte"), "co1");
    await user.selectOptions(destino.getByLabelText("Materia"), "m1");
    await user.selectOptions(destino.getByLabelText("Cohorte"), "co2");
    await user.type(screen.getByLabelText("Nueva vigencia desde"), "2027-03-01");
    await user.click(screen.getByRole("button", { name: "Clonar equipo" }));
    await waitFor(() => expect(enviados).toEqual([{ materia_id_origen: "m1", carrera_id_origen: "car1", cohorte_id_origen: "co1", materia_id_destino: "m1", carrera_id_destino: "car1", cohorte_id_destino: "co2", desde_nuevo: "2027-03-01" }]));
  });
});

it("Grilla salarial: an edit without end date sends null", async () => {
  responder("/api/v1/liquidaciones/grilla/base", [{ id: "s1", tenant_id: "t1", rol: "TUTOR", monto: 60000, desde: "2026-01-01", hasta: null, created_at: "" }]);
  const enviados = capturar("patch", "/api/v1/liquidaciones/grilla/base/:id");
  const user = abrir(<GrillaSalarialPage />);
  await user.click(await screen.findByRole("button", { name: "Editar" }));
  await user.click(screen.getByRole("button", { name: "Guardar" }));
  await waitFor(() => expect(enviados).toEqual([{ rol: "TUTOR", monto: 60000, desde: "2026-01-01", hasta: null }]));
});

describe("Comunicar", () => {
  it("sends the template and the student ids", async () => {
    const enviados = capturar("post", "/api/v1/comunicaciones/");
    const user = userEvent.setup();
    renderComisionPage(ComunicarAtrasadosPage, { path: "comunicar", locationState: { alumnoIds: ["e1"] } });
    await user.type(screen.getByLabelText(/asunto/i), "Entregas");
    await user.type(screen.getByLabelText(/cuerpo del mensaje/i), "Hola");
    await user.click(screen.getByRole("button", { name: /enviar mensajes/i }));
    await waitFor(() => expect(enviados).toHaveLength(1));
    expect(enviados[0]).toEqual({ materia_id: "m1", alumno_ids: ["e1"], plantilla: { asunto: "Entregas", cuerpo: "Hola" } });
  });
});

describe("Importar calificaciones", () => {
  it("sends the teacher's assignment and a real multipart file", async () => {
    let asignacion: string | null = null;
    let tipo: string | null = null;
    server.use(
      http.post(`${API}/api/v1/calificaciones/importar`, ({ request }) => {
        asignacion = new URL(request.url).searchParams.get("asignacion_id");
        tipo = request.headers.get("content-type");
        return HttpResponse.json({ actividades: [], warnings: [], preview: [] });
      })
    );
    const user = userEvent.setup();
    renderComisionPage(ImportarCalificacionesPage, { path: "importar" });
    await user.upload(screen.getByTestId("file-input"), new File(["a"], "notas.csv", { type: "text/csv" }));
    const subir = screen.getByRole("button", { name: /subir archivo/i });
    await waitFor(() => expect(subir).toBeEnabled());
    await user.click(subir);
    await waitFor(() => expect(asignacion).toBe("a1"));
    expect(tipo).toContain("multipart/form-data");
  });
});
