import { z } from "zod";

// ---------------------------------------------------------------------------
// Zod schemas for API response validation
// ---------------------------------------------------------------------------

export const tokenPairSchema = z.object({
  access_token: z.string(),
  refresh_token: z.string(),
  token_type: z.string().optional(),
});

export const mfaChallengeSchema = z.object({
  mfa_required: z.literal(true),
  mfa_token: z.string(),
});

export const loginResponseSchema = z.union([
  mfaChallengeSchema,
  tokenPairSchema,
]);

export const userMeResponseSchema = z.object({
  id: z.string().uuid(),
  email: z.string().email(),
  nombre: z.string().nullable(),
  roles: z.array(z.string()),
  permissions: z.array(z.string()),
});

// ---------------------------------------------------------------------------
// TypeScript types (inferred from schemas)
// ---------------------------------------------------------------------------

export type TokenPair = z.infer<typeof tokenPairSchema>;
export type MfaChallengeResponse = z.infer<typeof mfaChallengeSchema>;
export type UserMeResponse = z.infer<typeof userMeResponseSchema>;

export interface UserProfile {
  id: string;
  email: string;
  nombre: string | null;
  roles: string[];
  permissions: string[];
}

// Discriminated union for login result
export type LoginResult =
  | { success: true; mfaRequired?: false }
  | { success: false; mfaRequired: true; mfaToken: string };

export interface SessionContextType {
  user: UserProfile | null;
  permissions: string[];
  isAuthenticated: boolean;
  isLoading: boolean;
  login: (email: string, password: string) => Promise<LoginResult>;
  logout: () => Promise<void>;
  completeMfa: (mfaToken: string, totpCode: string) => Promise<void>;
  setTokens: (accessToken: string, refreshToken?: string) => void;
}
