/**
 * features/auth/pages/ForgotPasswordPage.tsx — Request password reset.
 *
 * Sends email to POST /api/auth/forgot.
 * Shows generic confirmation (no user enumeration — same message regardless).
 */
import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { Link } from "react-router-dom";
import { requestPasswordReset } from "../services/authService";

const forgotSchema = z.object({
  email: z.string().email("Ingresá un email válido"),
});

type ForgotFormData = z.infer<typeof forgotSchema>;

export function ForgotPasswordPage() {
  const [submitted, setSubmitted] = useState(false);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<ForgotFormData>({ resolver: zodResolver(forgotSchema) });

  const onSubmit = async (data: ForgotFormData) => {
    try {
      await requestPasswordReset(data.email);
    } catch {
      // Swallow errors — never reveal if email exists (anti-enumeration)
    }
    setSubmitted(true);
  };

  if (submitted) {
    return (
      <div className="flex items-center justify-center min-h-screen bg-neutral-50">
        <div className="bg-white rounded-xl shadow-sm border border-neutral-200 p-8 w-full max-w-sm text-center">
          <div className="text-4xl mb-4">✉️</div>
          <h1 className="text-xl font-semibold text-neutral-800 mb-2">
            Revisá tu correo
          </h1>
          <p className="text-sm text-neutral-500 mb-6">
            Si el email existe en el sistema, recibirás las instrucciones para
            restablecer tu contraseña.
          </p>
          <Link
            to="/login"
            className="text-sm text-brand-500 hover:text-brand-600 hover:underline"
          >
            Volver al inicio de sesión
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div className="flex items-center justify-center min-h-screen bg-neutral-50">
      <div className="bg-white rounded-xl shadow-sm border border-neutral-200 p-8 w-full max-w-sm">
        <h1 className="text-2xl font-bold text-neutral-800 mb-1">
          Recuperar contraseña
        </h1>
        <p className="text-sm text-neutral-500 mb-6">
          Ingresá tu email y te enviaremos las instrucciones.
        </p>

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

          <button
            type="submit"
            disabled={isSubmitting}
            className="w-full py-2 px-4 bg-brand-500 text-white rounded-md text-sm font-medium hover:bg-brand-600 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
          >
            {isSubmitting ? "Enviando..." : "Enviar instrucciones"}
          </button>
        </form>

        <div className="mt-4 text-center">
          <Link
            to="/login"
            className="text-xs text-neutral-500 hover:text-neutral-700 hover:underline"
          >
            Volver al inicio de sesión
          </Link>
        </div>
      </div>
    </div>
  );
}
