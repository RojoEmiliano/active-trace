/**
 * tests/mocks/handlers.ts — MSW request handlers for auth + comision endpoints.
 */
import { http, HttpResponse } from "msw";

const BASE_URL = "http://localhost:8000";

export const handlers = [
  // POST /api/auth/login — success
  http.post(`${BASE_URL}/api/auth/login`, async ({ request }) => {
    const body = (await request.json()) as { email: string; password: string };

    if (body.email === "mfa@test.com" && body.password === "password123") {
      return HttpResponse.json({
        mfa_required: true,
        mfa_token: "mock-mfa-token",
      });
    }

    if (body.email === "valid@test.com" && body.password === "password123") {
      return HttpResponse.json({
        access_token: "mock-access-token",
        refresh_token: "mock-refresh-token",
        token_type: "bearer",
      });
    }

    return HttpResponse.json(
      { detail: "Invalid credentials" },
      { status: 401 }
    );
  }),

  // POST /api/auth/refresh — success
  http.post(`${BASE_URL}/api/auth/refresh`, async ({ request }) => {
    const body = (await request.json()) as { refresh_token: string };
    if (body.refresh_token === "mock-refresh-token") {
      return HttpResponse.json({
        access_token: "new-access-token",
        refresh_token: "new-refresh-token",
        token_type: "bearer",
      });
    }
    return HttpResponse.json({ detail: "Invalid refresh token" }, { status: 401 });
  }),

  // POST /api/auth/logout
  http.post(`${BASE_URL}/api/auth/logout`, () => {
    return HttpResponse.json({ message: "Logged out" });
  }),

  // GET /api/auth/me
  http.get(`${BASE_URL}/api/auth/me`, ({ request }) => {
    const auth = request.headers.get("Authorization");
    if (!auth || !auth.startsWith("Bearer ")) {
      return HttpResponse.json({ detail: "Unauthorized" }, { status: 401 });
    }
    return HttpResponse.json({
      id: "00000000-0000-0000-0000-000000000001",
      email: "valid@test.com",
      nombre: "Test User",
      roles: ["docente"],
      permissions: ["alumnos:ver"],
    });
  }),

  // POST /api/auth/forgot
  http.post(`${BASE_URL}/api/auth/forgot`, () => {
    return HttpResponse.json({ message: "If the email exists, you'll receive instructions." });
  }),

  // POST /api/auth/reset
  http.post(`${BASE_URL}/api/auth/reset`, () => {
    return HttpResponse.json({ message: "Password reset successful." });
  }),

  // ---------------------------------------------------------------------------
  // Comision module handlers
  // ---------------------------------------------------------------------------

  // POST /api/v1/calificaciones/importar
  http.post(`${BASE_URL}/api/v1/calificaciones/importar`, () => {
    return HttpResponse.json({
      actividades_detectadas: [
        { nombre: "TP1", tipo: "numerica" },
        { nombre: "Parcial 1", tipo: "numerica" },
      ],
      total_alumnos: 25,
      mensaje: "Importación exitosa",
    });
  }),

  // GET /api/v1/analisis/atrasados
  http.get(`${BASE_URL}/api/v1/analisis/atrasados`, () => {
    return HttpResponse.json([
      {
        alumno_id: "a1",
        nombre: "Ana García",
        email: "ana@test.com",
        cohorte_id: "2024-1",
        entregas_faltantes: 3,
        calificacion_promedio: 45.0,
      },
      {
        alumno_id: "a2",
        nombre: "Bruno López",
        email: "bruno@test.com",
        cohorte_id: "2024-1",
        entregas_faltantes: 1,
        calificacion_promedio: null,
      },
    ]);
  }),

  // GET /api/v1/comunicaciones
  http.get(`${BASE_URL}/api/v1/comunicaciones`, () => {
    return HttpResponse.json([
      {
        id: "c1",
        materia_id: "m1",
        destinatario_email: "ana@test.com",
        destinatario_nombre: "Ana García",
        asunto: "Recordatorio de entregas",
        cuerpo: "Por favor ponete al día con los TP.",
        estado: "Enviado",
        created_at: "2025-06-01T10:00:00Z",
      },
    ]);
  }),

  // POST /api/v1/comunicaciones
  http.post(`${BASE_URL}/api/v1/comunicaciones`, () => {
    return HttpResponse.json([
      {
        id: "c2",
        materia_id: "m1",
        destinatario_email: "bruno@test.com",
        destinatario_nombre: "Bruno López",
        asunto: "Recordatorio",
        cuerpo: "Completá tus entregas.",
        estado: "Pendiente",
        created_at: "2025-06-02T08:00:00Z",
      },
    ]);
  }),

  // GET /api/v1/comunicaciones/:id/estado
  http.get(`${BASE_URL}/api/v1/comunicaciones/:id/estado`, ({ params }) => {
    return HttpResponse.json({ id: params["id"], estado: "Enviado" });
  }),

  // GET /api/v1/umbral/:materiaId
  http.get(`${BASE_URL}/api/v1/umbral/:materiaId`, () => {
    return HttpResponse.json({
      materia_id: "m1",
      porcentaje: 60,
      ventana_dias: 30,
    });
  }),

  // PATCH /api/v1/umbral/:materiaId
  http.patch(`${BASE_URL}/api/v1/umbral/:materiaId`, async ({ request }) => {
    const body = (await request.json()) as {
      porcentaje: number;
      ventana_dias: number | null;
    };
    return HttpResponse.json({
      materia_id: "m1",
      porcentaje: body.porcentaje,
      ventana_dias: body.ventana_dias,
    });
  }),

  // GET /api/v1/metricas/docente
  http.get(`${BASE_URL}/api/v1/metricas/docente`, () => {
    return HttpResponse.json({
      total_importaciones: 5,
      total_comunicaciones_enviadas: 12,
      ultima_importacion: "2025-06-01T09:00:00Z",
      ultimas_calificaciones: [
        {
          alumno_nombre: "Ana García",
          actividad: "TP1",
          calificacion: 8,
          fecha: "2025-05-31T10:00:00Z",
        },
        {
          alumno_nombre: "Bruno López",
          actividad: "Parcial 1",
          calificacion: 5,
          fecha: "2025-05-30T10:00:00Z",
        },
      ],
    });
  }),

  // ---------------------------------------------------------------------------
  // Coordinacion module handlers
  // ---------------------------------------------------------------------------

  // GET /api/v1/equipos/mis-asignaciones
  http.get(`${BASE_URL}/api/v1/equipos/mis-asignaciones`, () => {
    return HttpResponse.json([
      {
        id: "a1",
        tenant_id: "t1",
        usuario_id: "u1",
        rol_id: "r1",
        desde: "2025-03-01",
        hasta: "2025-07-31",
        materia_id: "m1",
        carrera_id: "c1",
        cohorte_id: "co1",
        comisiones: ["A"],
        responsable_id: null,
        estado_vigencia: "vigente",
        created_at: "2025-01-01T00:00:00Z",
        updated_at: "2025-01-01T00:00:00Z",
      },
    ]);
  }),

  // GET /api/v1/equipos/
  http.get(`${BASE_URL}/api/v1/equipos/`, () => {
    return HttpResponse.json([
      {
        id: "a1",
        tenant_id: "t1",
        usuario_id: "u1",
        rol_id: "r1",
        desde: "2025-03-01",
        hasta: "2025-07-31",
        materia_id: "m1",
        carrera_id: "c1",
        cohorte_id: "co1",
        comisiones: ["A"],
        responsable_id: null,
        estado_vigencia: "vigente",
        created_at: "2025-01-01T00:00:00Z",
        updated_at: "2025-01-01T00:00:00Z",
      },
      {
        id: "a2",
        tenant_id: "t1",
        usuario_id: "u2",
        rol_id: "r2",
        desde: "2025-03-01",
        hasta: null,
        materia_id: "m2",
        carrera_id: "c1",
        cohorte_id: "co1",
        comisiones: [],
        responsable_id: null,
        estado_vigencia: "vigente",
        created_at: "2025-01-01T00:00:00Z",
        updated_at: "2025-01-01T00:00:00Z",
      },
    ]);
  }),

  // POST /api/v1/equipos/masiva
  http.post(`${BASE_URL}/api/v1/equipos/masiva`, () => {
    return HttpResponse.json(
      [
        {
          id: "a3",
          tenant_id: "t1",
          usuario_id: "u3",
          rol_id: "r1",
          desde: "2025-03-01",
          hasta: null,
          materia_id: "m1",
          carrera_id: "c1",
          cohorte_id: "co1",
          comisiones: [],
          responsable_id: null,
          estado_vigencia: "vigente",
          created_at: "2025-01-01T00:00:00Z",
          updated_at: "2025-01-01T00:00:00Z",
        },
      ],
      { status: 201 }
    );
  }),

  // POST /api/v1/equipos/clonar
  http.post(`${BASE_URL}/api/v1/equipos/clonar`, () => {
    return HttpResponse.json([], { status: 201 });
  }),

  // PATCH /api/v1/equipos/vigencia
  http.patch(`${BASE_URL}/api/v1/equipos/vigencia`, () => {
    return HttpResponse.json({ actualizadas: 3 });
  }),

  // GET /api/v1/avisos/
  http.get(`${BASE_URL}/api/v1/avisos/`, () => {
    return HttpResponse.json([
      {
        id: "av1",
        tenant_id: "t1",
        titulo: "Inicio de cuatrimestre",
        cuerpo: "Bienvenidos al cuatrimestre 2025.",
        alcance: "global",
        severidad: "info",
        materia_id: null,
        cohorte_id: null,
        rol_destino: null,
        requiere_ack: false,
        orden: 0,
        inicio_en: "2025-03-01T00:00:00Z",
        fin_en: null,
        activo: true,
        created_at: "2025-01-01T00:00:00Z",
        updated_at: "2025-01-01T00:00:00Z",
      },
    ]);
  }),

  // POST /api/v1/avisos/
  http.post(`${BASE_URL}/api/v1/avisos/`, async ({ request }) => {
    const body = (await request.json()) as { titulo: string; cuerpo: string };
    return HttpResponse.json(
      {
        id: "av2",
        tenant_id: "t1",
        titulo: body.titulo,
        cuerpo: body.cuerpo,
        alcance: "global",
        severidad: "info",
        materia_id: null,
        cohorte_id: null,
        rol_destino: null,
        requiere_ack: false,
        orden: 0,
        inicio_en: "2025-03-01T00:00:00Z",
        fin_en: null,
        activo: true,
        created_at: "2025-01-01T00:00:00Z",
        updated_at: "2025-01-01T00:00:00Z",
      },
      { status: 201 }
    );
  }),

  // PUT /api/v1/avisos/:id
  http.put(`${BASE_URL}/api/v1/avisos/:id`, async ({ request, params }) => {
    const body = (await request.json()) as { titulo?: string };
    return HttpResponse.json({
      id: params["id"],
      tenant_id: "t1",
      titulo: body.titulo ?? "Aviso actualizado",
      cuerpo: "Cuerpo actualizado",
      alcance: "global",
      severidad: "info",
      materia_id: null,
      cohorte_id: null,
      rol_destino: null,
      requiere_ack: false,
      orden: 0,
      inicio_en: "2025-03-01T00:00:00Z",
      fin_en: null,
      activo: true,
      created_at: "2025-01-01T00:00:00Z",
      updated_at: "2025-01-02T00:00:00Z",
    });
  }),

  // DELETE /api/v1/avisos/:id
  http.delete(`${BASE_URL}/api/v1/avisos/:id`, () => {
    return new HttpResponse(null, { status: 204 });
  }),

  // GET /api/v1/avisos/:id/acks
  http.get(`${BASE_URL}/api/v1/avisos/:id/acks`, () => {
    return HttpResponse.json({ total_confirmados: 5, total_destinatarios_estimados: 20 });
  }),

  // POST /api/v1/avisos/:id/ack
  http.post(`${BASE_URL}/api/v1/avisos/:id/ack`, ({ params }) => {
    return HttpResponse.json({
      aviso_id: params["id"],
      usuario_id: "u1",
      confirmado_at: "2025-03-02T10:00:00Z",
    });
  }),

  // GET /api/tareas/
  http.get(`${BASE_URL}/api/tareas/`, () => {
    return HttpResponse.json({
      items: [
        {
          id: "tar1",
          tenant_id: "t1",
          titulo: "Revisar entregas TP1",
          descripcion: "Verificar que todos los alumnos hayan entregado.",
          asignado_a: "u1",
          asignado_por: "u2",
          estado: "abierta",
          materia_id: "m1",
          contexto_id: null,
          created_at: "2025-03-01T00:00:00Z",
          updated_at: "2025-03-01T00:00:00Z",
          deleted_at: null,
        },
        {
          id: "tar2",
          tenant_id: "t1",
          titulo: "Cargar notas parcial",
          descripcion: null,
          asignado_a: "u3",
          asignado_por: "u2",
          estado: "en_progreso",
          materia_id: "m2",
          contexto_id: null,
          created_at: "2025-03-05T00:00:00Z",
          updated_at: "2025-03-06T00:00:00Z",
          deleted_at: null,
        },
      ],
      total: 2,
      page: 1,
      page_size: 20,
    });
  }),

  // POST /api/tareas/
  http.post(`${BASE_URL}/api/tareas/`, async ({ request }) => {
    const body = (await request.json()) as { titulo: string };
    return HttpResponse.json(
      {
        id: "tar3",
        tenant_id: "t1",
        titulo: body.titulo,
        descripcion: null,
        asignado_a: "u1",
        asignado_por: "u2",
        estado: "abierta",
        materia_id: null,
        contexto_id: null,
        created_at: "2025-03-10T00:00:00Z",
        updated_at: "2025-03-10T00:00:00Z",
        deleted_at: null,
      },
      { status: 201 }
    );
  }),

  // PATCH /api/tareas/:id/estado
  http.patch(`${BASE_URL}/api/tareas/:id/estado`, async ({ request, params }) => {
    const body = (await request.json()) as { estado: string };
    return HttpResponse.json({
      id: params["id"],
      tenant_id: "t1",
      titulo: "Tarea actualizada",
      descripcion: null,
      asignado_a: "u1",
      asignado_por: "u2",
      estado: body.estado,
      materia_id: null,
      contexto_id: null,
      created_at: "2025-03-01T00:00:00Z",
      updated_at: "2025-03-10T00:00:00Z",
      deleted_at: null,
    });
  }),

  // GET /api/tareas/:id/comentarios
  http.get(`${BASE_URL}/api/tareas/:id/comentarios`, () => {
    return HttpResponse.json({ items: [], total: 0 });
  }),

  // POST /api/tareas/:id/comentarios
  http.post(`${BASE_URL}/api/tareas/:id/comentarios`, async ({ request, params }) => {
    const body = (await request.json()) as { texto: string };
    return HttpResponse.json(
      {
        id: "com1",
        tenant_id: "t1",
        tarea_id: params["id"],
        autor_id: "u2",
        texto: body.texto,
        creado_at: "2025-03-10T10:00:00Z",
      },
      { status: 201 }
    );
  }),

  // GET /api/v1/encuentros/admin
  http.get(`${BASE_URL}/api/v1/encuentros/admin`, () => {
    return HttpResponse.json([
      {
        id: "enc1",
        tenant_id: "t1",
        slot_id: "s1",
        fecha_hora: "2025-04-10T18:00:00Z",
        estado: "programado",
        meet_url: "https://meet.google.com/abc",
        video_url: null,
        comentario: null,
        created_at: "2025-03-01T00:00:00Z",
        updated_at: "2025-03-01T00:00:00Z",
      },
      {
        id: "enc2",
        tenant_id: "t1",
        slot_id: "s1",
        fecha_hora: "2025-04-17T18:00:00Z",
        estado: "realizado",
        meet_url: "https://meet.google.com/abc",
        video_url: "https://youtube.com/watch?v=xyz",
        comentario: null,
        created_at: "2025-03-01T00:00:00Z",
        updated_at: "2025-04-18T00:00:00Z",
      },
    ]);
  }),

  // GET /api/v1/coloquios/metricas
  http.get(`${BASE_URL}/api/v1/coloquios/metricas`, () => {
    return HttpResponse.json({
      total_alumnos_convocados: 45,
      convocatorias_activas: 3,
      reservas_activas: 28,
      notas_registradas: 12,
    });
  }),

  // GET /api/v1/coloquios/convocatorias
  http.get(`${BASE_URL}/api/v1/coloquios/convocatorias`, () => {
    return HttpResponse.json([
      {
        id: "conv1",
        tenant_id: "t1",
        materia_id: "m1",
        cohorte_id: "co1",
        tipo: "coloquio",
        instancia: "Coloquio Final",
        dias_disponibles: 3,
        fecha_inicio: "2025-07-01T00:00:00Z",
        cupos_por_dia: 10,
        created_at: "2025-06-01T00:00:00Z",
        cupos_libres: 2,
        convocados: 28,
        reservas_activas: 28,
      },
    ]);
  }),

  // POST /api/v1/coloquios/convocatorias
  http.post(`${BASE_URL}/api/v1/coloquios/convocatorias`, async ({ request }) => {
    const body = (await request.json()) as { instancia: string };
    return HttpResponse.json(
      {
        id: "conv2",
        tenant_id: "t1",
        materia_id: "m1",
        cohorte_id: "co1",
        tipo: "coloquio",
        instancia: body.instancia,
        dias_disponibles: 2,
        fecha_inicio: "2025-07-15T00:00:00Z",
        cupos_por_dia: 5,
        created_at: "2025-06-15T00:00:00Z",
        cupos_libres: 10,
        convocados: 0,
        reservas_activas: 0,
      },
      { status: 201 }
    );
  }),

  // PATCH /api/v1/coloquios/convocatorias/:id
  http.patch(`${BASE_URL}/api/v1/coloquios/convocatorias/:id`, async ({ params }) => {
    return HttpResponse.json({
      id: params["id"],
      tenant_id: "t1",
      materia_id: "m1",
      cohorte_id: "co1",
      tipo: "coloquio",
      instancia: "Coloquio Final (actualizado)",
      dias_disponibles: 3,
      fecha_inicio: "2025-07-01T00:00:00Z",
      cupos_por_dia: 10,
      created_at: "2025-06-01T00:00:00Z",
      cupos_libres: 2,
      convocados: 28,
      reservas_activas: 28,
    });
  }),

  // POST /api/v1/coloquios/convocatorias/:id/alumnos
  http.post(`${BASE_URL}/api/v1/coloquios/convocatorias/:id/alumnos`, () => {
    return HttpResponse.json({ total_vinculados: 15 }, { status: 201 });
  }),
];
