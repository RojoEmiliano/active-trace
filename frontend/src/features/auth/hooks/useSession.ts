/**
 * features/auth/hooks/useSession.ts — Session context + useSession hook.
 *
 * Design decision D-03: React Context is sufficient for session data that
 * changes rarely (login/logout) and is read by many components.
 */
import { createContext, useContext } from "react";
import type { SessionContextType } from "../types";

export const SessionContext = createContext<SessionContextType | null>(null);

export function useSession(): SessionContextType {
  const ctx = useContext(SessionContext);
  if (ctx === null) {
    throw new Error("useSession must be used inside <SessionProvider>");
  }
  return ctx;
}
