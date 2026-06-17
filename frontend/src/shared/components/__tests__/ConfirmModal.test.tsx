/**
 * ConfirmModal tests
 *
 * TDD cycle:
 *   CM-01: modal se abre cuando isOpen=true
 *   CM-02: cancelar cierra sin ejecutar onConfirm
 *   CM-03: confirmar ejecuta la acción
 *   CM-04: Escape cierra el modal
 *   CM-05: botón destructivo tiene clases rojas
 */
import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { ConfirmModal } from "../ConfirmModal";

function renderModal(props: Partial<Parameters<typeof ConfirmModal>[0]> = {}) {
  const defaults = {
    isOpen: true,
    onClose: vi.fn(),
    onConfirm: vi.fn(),
    title: "¿Confirmar acción?",
    description: "Esta acción no se puede deshacer.",
  };
  return render(<ConfirmModal {...defaults} {...props} />);
}

describe("ConfirmModal — visibilidad", () => {
  it("muestra el modal cuando isOpen=true", () => {
    renderModal({ isOpen: true });
    expect(screen.getByRole("dialog")).toBeInTheDocument();
    expect(screen.getByText("¿Confirmar acción?")).toBeInTheDocument();
  });

  it("no muestra el modal cuando isOpen=false", () => {
    renderModal({ isOpen: false });
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });
});

describe("ConfirmModal — acciones", () => {
  it("cancelar llama onClose y NO llama onConfirm", async () => {
    const user = userEvent.setup();
    const onClose = vi.fn();
    const onConfirm = vi.fn();

    renderModal({ onClose, onConfirm });

    await user.click(screen.getByRole("button", { name: /cancelar/i }));

    expect(onClose).toHaveBeenCalledOnce();
    expect(onConfirm).not.toHaveBeenCalled();
  });

  it("confirmar llama onConfirm", async () => {
    const user = userEvent.setup();
    const onConfirm = vi.fn();

    renderModal({ onConfirm });

    await user.click(screen.getByRole("button", { name: /confirmar/i }));

    expect(onConfirm).toHaveBeenCalledOnce();
  });

  it("Escape llama onClose", async () => {
    const user = userEvent.setup();
    const onClose = vi.fn();

    renderModal({ onClose });

    await user.keyboard("{Escape}");

    expect(onClose).toHaveBeenCalledOnce();
  });
});

describe("ConfirmModal — variante destructiva", () => {
  it("el botón confirm tiene clases rojas cuando isDestructive=true", () => {
    renderModal({ isDestructive: true, confirmLabel: "Eliminar" });
    const confirmBtn = screen.getByRole("button", { name: /eliminar/i });
    expect(confirmBtn.className).toContain("bg-red-600");
  });

  it("el botón confirm NO tiene clases rojas cuando isDestructive=false", () => {
    renderModal({ isDestructive: false });
    const confirmBtn = screen.getByRole("button", { name: /confirmar/i });
    expect(confirmBtn.className).not.toContain("bg-red-600");
    expect(confirmBtn.className).toContain("bg-blue-600");
  });
});
