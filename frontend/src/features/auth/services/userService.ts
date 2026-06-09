/**
 * features/auth/services/userService.ts — User profile API functions.
 */
import { apiClient } from "@/shared/services/api";
import { userMeResponseSchema, type UserProfile } from "../types";

export async function getCurrentUser(): Promise<UserProfile> {
  const res = await apiClient.get("/api/auth/me");
  const parsed = userMeResponseSchema.parse(res.data);
  return {
    id: parsed.id,
    email: parsed.email,
    nombre: parsed.nombre,
    roles: parsed.roles,
    permissions: parsed.permissions,
  };
}
