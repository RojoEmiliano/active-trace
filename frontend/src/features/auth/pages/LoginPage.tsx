/**
 * features/auth/pages/LoginPage.tsx — Email + password login form.
 *
 * - React Hook Form + Zod validation
 * - Calls SessionContext.login()
 * - On success: redirect to ?redirect param or /
 * - On mfa_required: redirect to /login/2fa with mfa_token state
 * - On error: inline form error (not toast/alert)
 */
import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { useNavigate, useSearchParams, Link } from "react-router-dom";
import { useSession } from "@/features/auth/hooks/useSession";

const loginSchema = z.object({
  email: z.string().email("Ingresá un email válido"),
  password: z.string().min(1, "La contraseña es obligatoria"),
});

type LoginFormData = z.infer<typeof loginSchema>;

export function LoginPage() {
  const { login } = useSession();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const [apiError, setApiError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<LoginFormData>({ resolver: zodResolver(loginSchema) });

  const onSubmit = async (data: LoginFormData) => {
    setApiError(null);
    try {
      const result = await login(data.email, data.password);
      if (!result.success && result.mfaRequired) {
        navigate("/login/2fa", { state: { mfaToken: result.mfaToken } });
        return;
      }
      const redirect = searchParams.get("redirect") ?? "/";
      navigate(redirect, { replace: true });
    } catch {
      setApiError("Credenciales inválidas. Verificá tu email y contraseña.");
    }
  };

  return (
    <div className="flex items-center justify-center min-h-screen bg-neutral-50">
      <div className="bg-white rounded-xl shadow-sm border border-neutral-200 p-8 w-full max-w-sm">
        <h1 className="text-2xl font-bold text-neutral-800 mb-1">activia-trace</h1>
        <p className="text-sm text-neutral-500 mb-6">Ingresá con tu cuenta institucional</p>

        <form onSubmit={handleSubmit(onSubmit)} noValidate className="space-y-4">
          <div>
            <label htmlFor="email" className="block text-sm font-medium text-neutral-700 mb-1">
              Email
            </label>
            <input
              id="email"
              type="email"
              autoComplete="email"
              {...register("email")}
              className="w-full px-3 py-2 border border-neutral-300 rounded-md text-sm focus:outline-none focus:ring-2 focus:ring-brand-500 focus:border-transparent"
              placeholder="usuario@institucion.edu.ar"
            />
            {errors.email && (
              <p className="mt-1 text-xs text-danger-600">{errors.email.message}</p>
            )}
          </div>

          <div>
            <label htmlFor="password" className="block text-sm font-medium text-neutral-700 mb-1">
              Contraseña
            </label>
            <input
              id="password"
              type="password"
              autoComplete="current-password"
              {...register("password")}
              className="w-full px-3 py-2 border border-neutral-300 rounded-md text-sm focus:outline-none focus:ring-2 focus:ring-brand-500 focus:border-transparent"
            />
            {errors.password && (
              <p className="mt-1 text-xs text-danger-600">{errors.password.message}</p>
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
            {isSubmitting ? "Ingresando..." : "Ingresar"}
          </button>
        </form>

        <div className="mt-4 text-center">
          <Link
            to="/forgot-password"
            className="text-xs text-brand-500 hover:text-brand-600 hover:underline"
          >
            ¿Olvidaste tu contraseña?
          </Link>
        </div>
      </div>
    </div>
  );
}
