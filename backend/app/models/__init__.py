"""
app/models/__init__.py — ORM model registry.

C-18:
  - SalarioBase (salario_base table) — grilla salarial base por rol
  - SalarioPlus (salario_plus table) — plus por grupo/rol
  - Liquidacion (liquidacion table) — resultado calculado por docente/período
  - Factura (factura table) — comprobante de docente facturante
  - LiquidacionEstado (enum) — abierta/cerrada
  - FacturaEstado (enum) — pendiente/abonada

C-20:
  - HiloMensaje (hilos_mensaje table) — hilo de mensajería interna
  - MensajeInterno (mensajes_internos table) — mensaje individual en un hilo
  - ParticipanteHilo (participantes_hilo table) — relación N:N hilo <-> usuario

C-15:
  - Aviso (aviso table) — aviso institucional multi-alcance con ventana de vigencia
  - AcknowledgmentAviso (acknowledgment_aviso table) — confirmaciones de lectura

Import all models here so that SQLAlchemy's Base.metadata discovers their
table definitions. Alembic's env.py imports Base (which imports this module
via app.models) to enable --autogenerate detection.

C-02:
  - Tenant (tenants table) — the multi-tenant isolation root

C-03:
  - Usuario (usuarios table) — auth record
  - RefreshToken (refresh_tokens table) — JWT rotation + family invalidation
  - PasswordResetToken (password_reset_tokens table) — one-use recovery token

C-04:
  - Permiso (permisos table) — catálogo global de permisos 'modulo:accion'
  - Rol (roles table) — catálogo de roles per-tenant
  - RolPermiso (rol_permiso table) — asociación m:n Rol <-> Permiso

C-05:
  - AuditLog (audit_log table) — append-only audit ledger

C-06:
  - Carrera (carrera table) — programa académico del tenant
  - Cohorte (cohorte table) — camada de estudiantes de una carrera
  - Materia (materia table) — catálogo de asignaturas del tenant

C-07:
  - UsuarioEstado (enum) — Activo/Inactivo
  - Asignacion (asignaciones table) — usuario ↔ rol ↔ contexto con vigencia temporal

C-13:
  - SlotEncuentro (slot_encuentro table) — plantilla de encuentro
  - InstanciaEncuentro (instancia_encuentro table) — ocurrencia concreta
  - Guardia (guardia table) — registro de guardia de atención

C-14:
  - Evaluacion (evaluacion table) — convocatoria de evaluación oral
  - EvaluacionAlumno (evaluacion_alumno table) — alumnos habilitados M:N
  - ReservaEvaluacion (reserva_evaluacion table) — reserva de turno por ALUMNO
  - ResultadoEvaluacion (resultado_evaluacion table) — nota final

C-17:
  - ProgramaMateria (programa_materia table) — programa oficial de materia por carrera × cohorte
  - FechaAcademica (fecha_academica table) — calendario de fechas evaluativas
"""
from app.models.tenant import Tenant, TenantEstado  # noqa: F401
from app.models.usuario import (  # noqa: F401
    Usuario,
    UsuarioEstado,
    RefreshToken,
    PasswordResetToken,
)
from app.models.permiso import Permiso  # noqa: F401
from app.models.rol import Rol, RolPermiso  # noqa: F401
from app.models.usuario_rol import UsuarioRol  # noqa: F401
from app.models.audit_log import AuditLog  # noqa: F401
from app.models.carrera import Carrera, CarreraEstado  # noqa: F401
from app.models.cohorte import Cohorte, CohorteEstado  # noqa: F401
from app.models.materia import Materia, MateriaEstado  # noqa: F401
from app.models.asignacion import Asignacion  # noqa: F401
from app.models.version_padron import VersionPadron  # noqa: F401
from app.models.entrada_padron import EntradaPadron  # noqa: F401
from app.models.calificacion import Calificacion, OrigenCalificacion  # noqa: F401
from app.models.umbral_materia import UmbralMateria  # noqa: F401
from app.models.comunicacion import Comunicacion, ComunicacionEstado  # noqa: F401
from app.models.encuentros import (  # noqa: F401
    SlotEncuentro,
    InstanciaEncuentro,
    TipoEncuentro,
    ModalidadEncuentro,
    EstadoInstancia,
)
from app.models.guardia import Guardia  # noqa: F401
from app.models.evaluacion import (  # noqa: F401
    Evaluacion,
    EvaluacionTipo,
    EvaluacionAlumno,
    ReservaEvaluacion,
    ReservaEstado,
    ResultadoEvaluacion,
)
from app.models.aviso import (  # noqa: F401
    Aviso,
    AvisoAlcance,
    AvisoSeveridad,
    AcknowledgmentAviso,
)
from app.models.programa_materia import ProgramaMateria  # noqa: F401
from app.models.fecha_academica import FechaAcademica, TipoFechaAcademica  # noqa: F401
from app.tareas.models import Tarea, ComentarioTarea, EstadoTarea  # noqa: F401
from app.models.mensajeria import HiloMensaje, MensajeInterno, ParticipanteHilo  # noqa: F401
from app.models.liquidacion import (  # noqa: F401
    SalarioBase,
    SalarioPlus,
    Liquidacion,
    LiquidacionEstado,
)
from app.models.factura import Factura, FacturaEstado  # noqa: F401

__all__ = [
    "Tenant",
    "TenantEstado",
    "Usuario",
    "RefreshToken",
    "PasswordResetToken",
    "Permiso",
    "Rol",
    "RolPermiso",
    "UsuarioRol",
    "AuditLog",
    "Carrera",
    "CarreraEstado",
    "Cohorte",
    "CohorteEstado",
    "Materia",
    "MateriaEstado",
    "UsuarioEstado",
    "Asignacion",
    "VersionPadron",
    "EntradaPadron",
    "Calificacion",
    "OrigenCalificacion",
    "UmbralMateria",
    "Comunicacion",
    "ComunicacionEstado",
    "SlotEncuentro",
    "InstanciaEncuentro",
    "TipoEncuentro",
    "ModalidadEncuentro",
    "EstadoInstancia",
    "Guardia",
    "Evaluacion",
    "EvaluacionTipo",
    "EvaluacionAlumno",
    "ReservaEvaluacion",
    "ReservaEstado",
    "ResultadoEvaluacion",
    "Aviso",
    "AvisoAlcance",
    "AvisoSeveridad",
    "AcknowledgmentAviso",
    "ProgramaMateria",
    "FechaAcademica",
    "TipoFechaAcademica",
    "Tarea",
    "ComentarioTarea",
    "EstadoTarea",
    "HiloMensaje",
    "MensajeInterno",
    "ParticipanteHilo",
    "SalarioBase",
    "SalarioPlus",
    "Liquidacion",
    "LiquidacionEstado",
    "Factura",
    "FacturaEstado",
]
