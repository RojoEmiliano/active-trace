/**
 * features/coloquios/services/coloquioAlumnoService.ts
 *
 * API calls for the alumno coloquios module.
 *
 * Endpoints (backend, require coloquios:reservar):
 *   GET    /api/v1/coloquios/mis-reservas
 *   POST   /api/v1/coloquios/convocatorias/{evaluacionId}/reservas
 *   DELETE /api/v1/coloquios/reservas/{reservaId}
 */
import { apiClient } from "@/shared/services/api";
import type { ReservaAlumno } from "../types";

const BASE = "/api/v1/coloquios";

export async function getMisReservas(): Promise<ReservaAlumno[]> {
  const { data } = await apiClient.get<ReservaAlumno[]>(`${BASE}/mis-reservas`);
  return data;
}

export async function reservarTurno(
  evaluacionId: string,
  fechaHora: string
): Promise<ReservaAlumno> {
  const { data } = await apiClient.post<ReservaAlumno>(
    `${BASE}/convocatorias/${evaluacionId}/reservas`,
    { fecha_hora: fechaHora }
  );
  return data;
}

export async function cancelarReserva(reservaId: string): Promise<void> {
  await apiClient.delete(`${BASE}/reservas/${reservaId}`);
}

export async function getMisConvocatorias() {
  const { data } = await apiClient.get<import("@/features/coordinacion/coloquios/types").ConvocatoriaOut[]>(
    `${BASE}/convocatorias/mis-convocatorias`
  );
  return data;
}
