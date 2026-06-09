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
];
