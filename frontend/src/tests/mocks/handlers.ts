/**
 * tests/mocks/handlers.ts — MSW request handlers for auth + comision endpoints.
 */
import { http, HttpResponse } from "msw";
import { BASE_URL } from "../config";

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
  // ADR-004: the frontend sends an empty body {}; refresh token is in the HttpOnly
  // cookie (in browsers). In JSDOM tests, cookies aren't sent, so we return success
  // unconditionally in the default handler. Tests that need 401 override this handler.
  http.post(`${BASE_URL}/api/auth/refresh`, () => {
    return HttpResponse.json({
      access_token: "new-access-token",
      refresh_token: "new-refresh-token",
      token_type: "bearer",
    });
  }),

  // POST /api/auth/logout
  http.post(`${BASE_URL}/api/auth/logout`, () => {
    return HttpResponse.json({ message: "Logged out" });
  }),

  // GET /api/auth/me
  // ADR-004: auth is via HttpOnly cookie in browsers. In JSDOM (Vitest), cookies
  // are not sent by axios even with withCredentials=true, so we cannot distinguish
  // "authenticated" from "unauthenticated" by cookie presence.
  //
  // Default: return 401 to simulate "no active session / no cookie".
  // This causes SessionProvider to start with isAuthenticated=false on mount,
  // which is the correct default state.
  //
  // Tests that need /api/auth/me to succeed (e.g. after a successful login)
  // must use server.use() to override this handler for the duration of that test.
  // See SessionProvider.test.tsx for the override pattern.
  http.get(`${BASE_URL}/api/auth/me`, () => {
    return HttpResponse.json({ detail: "Unauthorized" }, { status: 401 });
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
        entrada_padron_id: "ep1",
        nombre: "Ana",
        apellidos: "García",
        motivo: "actividad_faltante",
        actividades_faltantes: ["TP1", "TP2"],
        actividades_insuficientes: ["Parcial 1"],
      },
      {
        entrada_padron_id: "ep2",
        nombre: "Bruno",
        apellidos: "López",
        motivo: "nota_insuficiente",
        actividades_faltantes: ["TP3"],
        actividades_insuficientes: [],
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

  // GET /api/v1/umbral/
  http.get(`${BASE_URL}/api/v1/umbral/`, () => {
    return HttpResponse.json({
      id: "00000000-0000-0000-0000-000000000000",
      asignacion_id: "asig1",
      materia_id: "00000000-0000-0000-0000-000000000000",
      umbral_pct: 60,
      valores_aprobatorios: ["Satisfactorio", "Supera lo esperado"],
    });
  }),

  // POST /api/v1/umbral/
  http.post(`${BASE_URL}/api/v1/umbral/`, async ({ request }) => {
    const body = (await request.json()) as Record<string, unknown>;
    return HttpResponse.json({
      id: "umbral-1",
      asignacion_id: body["asignacion_id"],
      materia_id: body["materia_id"],
      umbral_pct: body["umbral_pct"] ?? 60,
      valores_aprobatorios: body["valores_aprobatorios"] ?? [],
    }, { status: 201 });
  }),

  // PUT /api/v1/umbral/:umbralId
  http.put(`${BASE_URL}/api/v1/umbral/:umbralId`, async ({ request, params }) => {
    const body = (await request.json()) as Record<string, unknown>;
    return HttpResponse.json({
      id: params["umbralId"],
      asignacion_id: "asig1",
      materia_id: "m1",
      umbral_pct: body["umbral_pct"] ?? 60,
      valores_aprobatorios: body["valores_aprobatorios"] ?? [],
    });
  }),

  // GET /api/v1/monitores/seguimiento
  http.get(`${BASE_URL}/api/v1/monitores/seguimiento`, () => {
    return HttpResponse.json([
      {
        entrada_padron_id: "ep1",
        nombre: "Ana",
        apellidos: "García",
        comision: "A",
        materia_id: "m1",
        total_actividades: 5,
        aprobadas: 3,
        reprobadas: 1,
        sin_calificar: 1,
        atrasado: true,
      },
      {
        entrada_padron_id: "ep2",
        nombre: "Bruno",
        apellidos: "López",
        comision: "A",
        materia_id: "m1",
        total_actividades: 5,
        aprobadas: 5,
        reprobadas: 0,
        sin_calificar: 0,
        atrasado: false,
      },
    ]);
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
        usuario_nombre: "u1",
        usuario_apellidos: "Apellido1",
        rol_id: "r1",
        rol_nombre: "r1",
        desde: "2025-03-01",
        hasta: "2025-07-31",
        materia_id: "m1",
        materia_nombre: "m1",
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
        usuario_nombre: "u2",
        usuario_apellidos: "Apellido2",
        rol_id: "r2",
        rol_nombre: "r2",
        desde: "2025-03-01",
        hasta: null,
        materia_id: "m2",
        materia_nombre: "m2",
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

  // ---------------------------------------------------------------------------
  // Finanzas module handlers
  // ---------------------------------------------------------------------------

  // GET /api/v1/liquidaciones/grilla/base
  http.get(`${BASE_URL}/api/v1/liquidaciones/grilla/base`, () => {
    return HttpResponse.json([
      { id: "sb1", tenant_id: "t1", rol: "PROFESOR", monto: 50000, desde: "2026-01-01", hasta: null, created_at: "2026-01-01T00:00:00Z" },
      { id: "sb2", tenant_id: "t1", rol: "TUTOR", monto: 35000, desde: "2026-01-01", hasta: null, created_at: "2026-01-01T00:00:00Z" },
    ]);
  }),

  // GET /api/v1/liquidaciones/grilla/plus
  http.get(`${BASE_URL}/api/v1/liquidaciones/grilla/plus`, () => {
    return HttpResponse.json([
      { id: "sp1", tenant_id: "t1", grupo: "A", rol: "PROFESOR", descripcion: "Plus comisión A", monto: 5000, desde: "2026-01-01", hasta: null, created_at: "2026-01-01T00:00:00Z" },
    ]);
  }),

  // GET /api/v1/liquidaciones
  http.get(`${BASE_URL}/api/v1/liquidaciones`, () => {
    return HttpResponse.json([
      { id: "liq1", tenant_id: "t1", usuario_id: "u1", cohorte_id: "co1", periodo: "2026-05", monto_base: 50000, monto_plus: 5000, total: 55000, es_nexo: false, excluido_por_factura: false, estado: "abierta", created_at: "2026-05-01T00:00:00Z", updated_at: "2026-05-01T00:00:00Z" },
      { id: "liq2", tenant_id: "t1", usuario_id: "u2", cohorte_id: "co1", periodo: "2026-05", monto_base: 35000, monto_plus: 0, total: 35000, es_nexo: true, excluido_por_factura: false, estado: "abierta", created_at: "2026-05-01T00:00:00Z", updated_at: "2026-05-01T00:00:00Z" },
    ]);
  }),

  // GET /api/v1/liquidaciones/kpis
  http.get(`${BASE_URL}/api/v1/liquidaciones/kpis`, () => {
    return HttpResponse.json({
      total_general: 90000,
      total_nexo: 35000,
      total_facturantes: 0,
      docentes_liquidados: 2,
      docentes_facturantes: 0,
    });
  }),

  // GET /api/v1/liquidaciones/historial
  http.get(`${BASE_URL}/api/v1/liquidaciones/historial`, () => {
    return HttpResponse.json([
      { cohorte_id: "co1", periodo: "2026-04", estado: "cerrada", total_consolidado: 85000, cerrada_at: "2026-04-30T23:59:00Z" },
      { cohorte_id: "co1", periodo: "2026-05", estado: "abierta", total_consolidado: 90000, cerrada_at: null },
    ]);
  }),

  // POST /api/v1/liquidaciones/calcular
  http.post(`${BASE_URL}/api/v1/liquidaciones/calcular`, () => {
    return HttpResponse.json([], { status: 200 });
  }),

  // POST /api/v1/liquidaciones/cerrar
  http.post(`${BASE_URL}/api/v1/liquidaciones/cerrar`, () => {
    return HttpResponse.json({ cerradas: 2 });
  }),

  // GET /api/v1/facturas
  http.get(`${BASE_URL}/api/v1/facturas`, () => {
    return HttpResponse.json([
      { id: "f1", tenant_id: "t1", usuario_id: "u3", periodo: "2026-05", detalle: "Factura mayo 2026", referencia_archivo: null, tamano_kb: null, monto: 40000, estado: "pendiente", abonada_at: null, created_at: "2026-05-31T00:00:00Z" },
    ]);
  }),

  // POST /api/v1/facturas
  http.post(`${BASE_URL}/api/v1/facturas`, async ({ request }) => {
    const body = (await request.json()) as { usuario_id: string; periodo: string; detalle: string };
    return HttpResponse.json(
      { id: "f2", tenant_id: "t1", usuario_id: body.usuario_id, periodo: body.periodo, detalle: body.detalle, referencia_archivo: null, tamano_kb: null, monto: null, estado: "pendiente", abonada_at: null, created_at: "2026-06-01T00:00:00Z" },
      { status: 201 }
    );
  }),

  // PATCH /api/v1/facturas/:id/estado
  http.patch(`${BASE_URL}/api/v1/facturas/:id/estado`, ({ params }) => {
    return HttpResponse.json({ id: params["id"], tenant_id: "t1", usuario_id: "u3", periodo: "2026-05", detalle: "Factura mayo 2026", referencia_archivo: null, tamano_kb: null, monto: 40000, estado: "abonada", abonada_at: "2026-06-01T10:00:00Z", created_at: "2026-05-31T00:00:00Z" });
  }),

  // DELETE /api/v1/facturas/:id
  http.delete(`${BASE_URL}/api/v1/facturas/:id`, () => {
    return new HttpResponse(null, { status: 204 });
  }),

  // ---------------------------------------------------------------------------
  // Admin module handlers
  // ---------------------------------------------------------------------------

  // GET /api/v1/admin/carreras
  http.get(`${BASE_URL}/api/v1/admin/carreras`, () => {
    return HttpResponse.json([
      { id: "car1", tenant_id: "t1", codigo: "ING-INF", nombre: "Ingeniería Informática", estado: "activa", created_at: "2026-01-01T00:00:00Z", updated_at: "2026-01-01T00:00:00Z" },
      { id: "car2", tenant_id: "t1", codigo: "TEC-PROG", nombre: "Tecnicatura en Programación", estado: "activa", created_at: "2026-01-01T00:00:00Z", updated_at: "2026-01-01T00:00:00Z" },
    ]);
  }),

  // POST /api/v1/admin/carreras
  http.post(`${BASE_URL}/api/v1/admin/carreras`, async ({ request }) => {
    const body = (await request.json()) as { codigo: string; nombre: string };
    return HttpResponse.json({ id: "car3", tenant_id: "t1", codigo: body.codigo, nombre: body.nombre, estado: "activa", created_at: "2026-06-01T00:00:00Z", updated_at: "2026-06-01T00:00:00Z" }, { status: 201 });
  }),

  // PATCH /api/v1/admin/carreras/:id
  http.patch(`${BASE_URL}/api/v1/admin/carreras/:id`, async ({ params }) => {
    return HttpResponse.json({ id: params["id"], tenant_id: "t1", codigo: "UPD", nombre: "Carrera actualizada", estado: "activa", created_at: "2026-01-01T00:00:00Z", updated_at: "2026-06-01T00:00:00Z" });
  }),

  // GET /api/v1/admin/cohortes
  http.get(`${BASE_URL}/api/v1/admin/cohortes`, () => {
    return HttpResponse.json([
      { id: "co1", tenant_id: "t1", carrera_id: "car1", nombre: "2026-S1", anio: 2026, vig_desde: "2026-03-01", vig_hasta: null, estado: "activa", created_at: "2026-01-01T00:00:00Z", updated_at: "2026-01-01T00:00:00Z" },
    ]);
  }),

  // POST /api/v1/admin/cohortes
  http.post(`${BASE_URL}/api/v1/admin/cohortes`, async ({ request }) => {
    const body = (await request.json()) as { nombre: string };
    return HttpResponse.json({ id: "co2", tenant_id: "t1", carrera_id: "car1", nombre: body.nombre, anio: 2026, vig_desde: "2026-08-01", vig_hasta: null, estado: "activa", created_at: "2026-06-01T00:00:00Z", updated_at: "2026-06-01T00:00:00Z" }, { status: 201 });
  }),

  // GET /api/v1/admin/materias
  http.get(`${BASE_URL}/api/v1/admin/materias`, () => {
    return HttpResponse.json([
      { id: "mat1", tenant_id: "t1", codigo: "AED", nombre: "Algoritmos y Estructuras de Datos", estado: "activa", created_at: "2026-01-01T00:00:00Z", updated_at: "2026-01-01T00:00:00Z" },
      { id: "mat2", tenant_id: "t1", codigo: "BD1", nombre: "Bases de Datos I", estado: "activa", created_at: "2026-01-01T00:00:00Z", updated_at: "2026-01-01T00:00:00Z" },
    ]);
  }),

  // POST /api/v1/admin/materias
  http.post(`${BASE_URL}/api/v1/admin/materias`, async ({ request }) => {
    const body = (await request.json()) as { codigo: string; nombre: string };
    return HttpResponse.json({ id: "mat3", tenant_id: "t1", codigo: body.codigo, nombre: body.nombre, estado: "activa", created_at: "2026-06-01T00:00:00Z", updated_at: "2026-06-01T00:00:00Z" }, { status: 201 });
  }),

  // GET /api/v1/admin/usuarios
  http.get(`${BASE_URL}/api/v1/admin/usuarios`, () => {
    return HttpResponse.json([
      { id: "u1", email: "profesor@test.com", nombre: "Juan Docente", estado: "activo", facturador: false, created_at: "2026-01-01T00:00:00Z" },
      { id: "u2", email: "nexo@test.com", nombre: "María NEXO", estado: "activo", facturador: false, created_at: "2026-01-01T00:00:00Z" },
      { id: "u3", email: "facturador@test.com", nombre: "Carlos Factura", estado: "activo", facturador: true, created_at: "2026-01-01T00:00:00Z" },
    ]);
  }),

  // PATCH /api/v1/admin/usuarios/:id/estado
  http.patch(`${BASE_URL}/api/v1/admin/usuarios/:id/estado`, async ({ request, params }) => {
    const body = (await request.json()) as { estado: string };
    return HttpResponse.json({ id: params["id"], email: "u@test.com", nombre: "Usuario", estado: body.estado, facturador: false, created_at: "2026-01-01T00:00:00Z" });
  }),

  // GET /api/v1/auditoria/log
  http.get(`${BASE_URL}/api/v1/auditoria/log`, () => {
    return HttpResponse.json({
      items: [
        { id: "aud1", tenant_id: "t1", actor_id: "u1", impersonado_id: null, materia_id: null, accion: "LOGIN", detalle: { ip: "127.0.0.1" }, filas_afectadas: 0, ip: "127.0.0.1", user_agent: null, fecha_hora: "2026-06-09T10:00:00Z" },
        { id: "aud2", tenant_id: "t1", actor_id: "u2", impersonado_id: null, materia_id: null, accion: "LIQUIDACION_CALCULAR", detalle: { cohorte_id: "co1", periodo: "2026-05" }, filas_afectadas: 3, ip: "192.168.1.1", user_agent: null, fecha_hora: "2026-06-09T11:00:00Z" },
      ],
      total: 2,
    });
  }),
];
