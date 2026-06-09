/**
 * features/auth/pages/MfaPage.tsx — TOTP 2FA verification page.
 *
 * - Reads mfa_token from router location state (set by LoginPage)
 * - If no state present: redirect to /login (guard against direct navigation)
 * - Validates 6-digit TOTP code
 * - On success: calls completeMfa() → redirect to destination
 */
import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { useNavigate, useLocation, useSearchParams, Navigate } from "react-router-dom";
import { useSession } from "@/features/auth/hooks/useSession";

const mfaSchema = z.object({
  totpCode: z
    .string()
    .length(6, "El código debe tener exactamente 6 dígitos")
    .regex(/^\d{6}$/, "Solo se permiten dígitos"),
});

type MfaFormData = z.infer<typeof mfaSchema>;

interface LocationState {
  mfaToken?: string;
}

// Inner component — all hooks called unconditionally
function MfaForm({ mfaToken }: { mfaToken: string }) {
  const { completeMfa } = useSession();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const [apiError, setApiError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<MfaFormData>({ resolver: zodResolver(mfaSchema) });

  const onSubmit = async (data: MfaFormData) => {
    setApiError(null);
    try {
      await completeMfa(mfaToken, data.totpCode);
      const redirect = searchParams.get("redirect") ?? "/";
      navigate(redirect, { replace: true });
    } catch {
      setApiError("Código inválido. Verificá tu aplicación de autenticación.");
    }
  };

  return (
    <div className="flex items-center justify-center min-h-screen bg-neutral-50">
      <div className="bg-white rounded-xl shadow-sm border border-neutral-200 p-8 w-full max-w-sm">
        <h1 className="text-2xl font-bold text-neutral-800 mb-1">
          Verificación en dos pasos
        </h1>
        <p className="text-sm text-neutral-500 mb-6">
          Ingresá el código de 6 dígitos de tu aplicación de autenticación.
        </p>

        <form onSubmit={handleSubmit(onSubmit)} noValidate className="space-y-4">
          <div>
            <label
              htmlFor="totpCode"
              className="block text-sm font-medium text-neutral-700 mb-1"
            >
              Código TOTP
            </label>
            <input
              id="totpCode"
              type="text"
              inputMode="numeric"
              autoComplete="one-time-code"
              maxLength={6}
              {...register("totpCode")}
              className="w-full px-3 py-2 border border-neutral-300 rounded-md text-sm text-center tracking-widest text-lg focus:outline-none focus:ring-2 focus:ring-brand-500 focus:border-transparent"
              placeholder="000000"
            />
            {errors.totpCode && (
              <p className="mt-1 text-xs text-danger-600">{errors.totpCode.message}</p>
            )}
          </div>

          {apiError && (
            <div className="p-3 bg-danger-50 border border-danger-200 rounded-md">
              <p className="text-xs text-danger-600">{apiError}</p>
            </div>
          )}

          <button
            type="submit"
            disabled={isSubmitting}
            className="w-full py-2 px-4 bg-brand-500 text-white rounded-md text-sm font-medium hover:bg-brand-600 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
          >
            {isSubmitting ? "Verificando..." : "Verificar"}
          </button>
        </form>
      </div>
    </div>
  );
}

// Outer component — checks for mfa_token, redirects if absent
export function MfaPage() {
  const location = useLocation();
  const state = (location.state as LocationState | null) ?? {};

  if (!state.mfaToken) {
    return <Navigate to="/login" replace />;
  }

  return <MfaForm mfaToken={state.mfaToken} />;
}
