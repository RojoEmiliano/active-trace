import { apiClient } from "@/shared/services/api";
import type { AuditLog, AuditFiltros } from "../types";

export async function getAuditoriaLog(params?: AuditFiltros): Promise<AuditLog[]> {
  const { data } = await apiClient.get<{ items: AuditLog[]; total: number }>(
    "/api/v1/auditoria/log",
    { params }
  );
  return data.items;
}
