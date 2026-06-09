/**
 * features/comision/services/comunicacionesService.ts
 *
 * GET    /api/v1/comunicaciones?materia_id=
 * POST   /api/v1/comunicaciones
 * GET    /api/v1/comunicaciones/{id}/estado
 */
import { apiClient } from "@/shared/services/api";
import { z } from "zod";
import {
  comunicacionSchema,
  comunicacionEstadoResponseSchema,
  type Comunicacion,
  type CrearComunicacionRequest,
  type EstadoComunicacion,
} from "../types";

const comunicacionesListSchema = z.array(comunicacionSchema);

export async function fetchComunicaciones(
  materiaId: string
): Promise<Comunicacion[]> {
  const { data } = await apiClient.get<unknown>("/api/v1/comunicaciones", {
    params: { materia_id: materiaId },
  });
  return comunicacionesListSchema.parse(data);
}

export async function crearComunicaciones(
  payload: CrearComunicacionRequest
): Promise<Comunicacion[]> {
  const { data } = await apiClient.post<unknown>(
    "/api/v1/comunicaciones",
    payload
  );
  return comunicacionesListSchema.parse(data);
}

export async function fetchEstadoComunicacion(
  id: string
): Promise<{ id: string; estado: EstadoComunicacion }> {
  const { data } = await apiClient.get<unknown>(
    `/api/v1/comunicaciones/${id}/estado`
  );
  return comunicacionEstadoResponseSchema.parse(data);
}
