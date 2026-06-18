"""023 — Seed de datos de dominio para testing manual.

Crea datos de dominio completos para que cada módulo tenga datos al testear:
  - 1 carrera: Ingeniería en Sistemas de Información (ISI)
  - 2 cohortes: 2026-S1 (activa), 2025-S2 (cerrada)
  - 3 materias: Bases de Datos (BDD), Programación Avanzada (PA), Metodología (MS)
  - Asignaciones: coordinador → BDD/2026-S1, profesor → BDD/2026-S1, pablo → PA/2026-S1, tutor → PA/2026-S1
  - 5 usuarios alumno con rol ALUMNO (contraseña Admin1234!):
      lucia.fernandez@alumnos.utn.edu   → Lucía Fernández   (75% — OK)
      nicolas.romero@alumnos.utn.edu    → Nicolás Romero    (50% — ATRASADO)
      valentina.cruz@alumnos.utn.edu    → Valentina Cruz    (25% — ATRASADO)
      santiago.ruiz@alumnos.utn.edu     → Santiago Ruiz     (100% — OK)
      camila.diaz@alumnos.utn.edu       → Camila Díaz       (0%  — ATRASADO)
  - 1 version_padron activa + 5 entradas de padrón para BDD/2026-S1
  - 20 calificaciones con mix aprobados/reprobados (genera 3 alumnos atrasados)
  - 1 umbral_materia (60%) para asignación PROFESOR en BDD
  - 1 evaluacion (coloquio) para BDD/2026-S1
  - 3 evaluacion_alumno + 1 reserva

IDEMPOTENTE: check-before-insert en tablas sin unique constraint; ON CONFLICT DO NOTHING
             en tablas con constraint único.
Funciona con cualquier ENCRYPTION_KEY del entorno — cifra PII en runtime.

Revision ID: b1c2d3e4f5a6
Revises: a2b3c4d5e6f7
Create Date: 2026-06-17
"""
from __future__ import annotations

import os
import sys
import uuid
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "b1c2d3e4f5a6"
down_revision: Union[str, None] = "a2b3c4d5e6f7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

SEED_PASSWORD = "Admin1234!"

ALUMNOS_SEED = [
    # (email, nombre, apellidos)
    ("lucia.fernandez@alumnos.utn.edu",  "Lucía",     "Fernández"),
    ("nicolas.romero@alumnos.utn.edu",   "Nicolás",   "Romero"),
    ("valentina.cruz@alumnos.utn.edu",   "Valentina", "Cruz"),
    ("santiago.ruiz@alumnos.utn.edu",    "Santiago",  "Ruiz"),
    ("camila.diaz@alumnos.utn.edu",      "Camila",    "Díaz"),
]

# (alumno_index, actividad, nota_textual, aprobado)
# Umbral 60% → atrasado si aprobadas/total < 0.60
CALIFICACIONES_SEED = [
    # Lucía: 3/4 = 75%  → OK
    (0, "TP 1", "Satisfactorio",      True),
    (0, "TP 2", "Satisfactorio",      True),
    (0, "TP 3", "Supera lo esperado", True),
    (0, "TP 4", "No Satisfactorio",   False),
    # Nicolás: 2/4 = 50% → ATRASADO
    (1, "TP 1", "Satisfactorio",      True),
    (1, "TP 2", "Satisfactorio",      True),
    (1, "TP 3", "No Satisfactorio",   False),
    (1, "TP 4", "No Presentado",      False),
    # Valentina: 1/4 = 25% → ATRASADO
    (2, "TP 1", "Satisfactorio",      True),
    (2, "TP 2", "No Satisfactorio",   False),
    (2, "TP 3", "No Presentado",      False),
    (2, "TP 4", "No Presentado",      False),
    # Santiago: 4/4 = 100% → OK
    (3, "TP 1", "Supera lo esperado", True),
    (3, "TP 2", "Satisfactorio",      True),
    (3, "TP 3", "Satisfactorio",      True),
    (3, "TP 4", "Supera lo esperado", True),
    # Camila: 0/4 = 0% → ATRASADO
    (4, "TP 1", "No Presentado",      False),
    (4, "TP 2", "No Presentado",      False),
    (4, "TP 3", "No Satisfactorio",   False),
    (4, "TP 4", "No Presentado",      False),
]


def _get(conn, sql: str, params: dict):
    return conn.execute(sa.text(sql), params).fetchone()


def _run(conn, sql: str, params: dict) -> None:
    conn.execute(sa.text(sql), params)


def upgrade() -> None:
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
    from app.core.security import encrypt_pii, hash_password, compute_email_lookup_hash

    enc_key = os.environ["ENCRYPTION_KEY"]
    password_hash = hash_password(SEED_PASSWORD)
    conn = op.get_bind()

    # ── 1. Tenant ────────────────────────────────────────────────────────────
    row = _get(conn, "SELECT id FROM tenants WHERE deleted_at IS NULL ORDER BY created_at LIMIT 1", {})
    if row is None:
        return
    tenant_id = str(row[0])

    # ── 2. Carrera ───────────────────────────────────────────────────────────
    _run(conn, """
        INSERT INTO carrera (id, tenant_id, codigo, nombre, estado, created_at, updated_at)
        VALUES (:id, :tid, 'ISI', 'Ingeniería en Sistemas de Información', 'Activa', now(), now())
        ON CONFLICT (tenant_id, codigo) DO NOTHING
    """, {"id": str(uuid.uuid4()), "tid": tenant_id})

    row = _get(conn, "SELECT id FROM carrera WHERE tenant_id = :tid AND codigo = 'ISI' AND deleted_at IS NULL", {"tid": tenant_id})
    if row is None:
        return
    carrera_id = str(row[0])

    # ── 3. Cohortes ──────────────────────────────────────────────────────────
    _run(conn, """
        INSERT INTO cohorte (id, tenant_id, carrera_id, nombre, anio, vig_desde, vig_hasta, estado, created_at, updated_at)
        VALUES (:id, :tid, :cid, '2026-S1', 2026, '2026-03-01', NULL, 'Activa', now(), now())
        ON CONFLICT (tenant_id, carrera_id, nombre) DO NOTHING
    """, {"id": str(uuid.uuid4()), "tid": tenant_id, "cid": carrera_id})

    row = _get(conn, "SELECT id FROM cohorte WHERE tenant_id = :tid AND carrera_id = :cid AND nombre = '2026-S1' AND deleted_at IS NULL", {"tid": tenant_id, "cid": carrera_id})
    if row is None:
        return
    coh_2026_id = str(row[0])

    _run(conn, """
        INSERT INTO cohorte (id, tenant_id, carrera_id, nombre, anio, vig_desde, vig_hasta, estado, created_at, updated_at)
        VALUES (:id, :tid, :cid, '2025-S2', 2025, '2025-08-01', '2026-03-01', 'Inactiva', now(), now())
        ON CONFLICT (tenant_id, carrera_id, nombre) DO NOTHING
    """, {"id": str(uuid.uuid4()), "tid": tenant_id, "cid": carrera_id})

    # ── 4. Materias ──────────────────────────────────────────────────────────
    materias_data = [
        ("BDD", "Bases de Datos",           "Troncal"),
        ("PA",  "Programación Avanzada",     "Troncal"),
        ("MS",  "Metodología de Sistemas",   "Complementaria"),
    ]
    materia_ids: dict[str, str] = {}
    for codigo, nombre, categoria in materias_data:
        _run(conn, """
            INSERT INTO materia (id, tenant_id, codigo, nombre, categoria, estado, created_at, updated_at)
            VALUES (:id, :tid, :codigo, :nombre, :categoria, 'Activa', now(), now())
            ON CONFLICT (tenant_id, codigo) DO NOTHING
        """, {"id": str(uuid.uuid4()), "tid": tenant_id, "codigo": codigo, "nombre": nombre, "categoria": categoria})

        row = _get(conn, "SELECT id FROM materia WHERE tenant_id = :tid AND codigo = :c AND deleted_at IS NULL", {"tid": tenant_id, "c": codigo})
        if row:
            materia_ids[codigo] = str(row[0])

    if "BDD" not in materia_ids:
        return
    bdd_id = materia_ids["BDD"]
    pa_id = materia_ids.get("PA")

    # ── 5. Obtener usuarios seed (ya creados por migración 019) ──────────────
    user_ids: dict[str, str] = {}
    for key, email in {
        "coordinador":  "coordinador@utn.edu",
        "profesor":     "profesor@utn.edu",
        "profesorPablo": "profesorPablo@utn.edu",
        "tutor":        "tutor@utn.edu",
    }.items():
        h = compute_email_lookup_hash(email)
        row = _get(conn, "SELECT id FROM usuarios WHERE email_lookup_hash = :h AND deleted_at IS NULL", {"h": h})
        if row:
            user_ids[key] = str(row[0])

    if "coordinador" not in user_ids or "profesor" not in user_ids:
        return

    # ── 6. Roles ─────────────────────────────────────────────────────────────
    rol_ids: dict[str, str] = {}
    for nombre_rol in ["PROFESOR", "COORDINADOR", "ALUMNO", "TUTOR"]:
        row = _get(conn, "SELECT id FROM roles WHERE nombre = :n AND tenant_id = :tid AND deleted_at IS NULL", {"n": nombre_rol, "tid": tenant_id})
        if row:
            rol_ids[nombre_rol] = str(row[0])

    if "PROFESOR" not in rol_ids or "COORDINADOR" not in rol_ids:
        return

    # ── 7. Asignaciones contextuales (materia + cohorte) ────────────────────
    def get_or_create_asignacion(usuario_id: str, rol_id: str, materia_id: str, cohorte_id: str) -> str:
        row = _get(conn, """
            SELECT id FROM asignaciones
            WHERE tenant_id = :tid AND usuario_id = :uid AND rol_id = :rid
              AND materia_id = :mid AND cohorte_id = :cid AND deleted_at IS NULL
        """, {"tid": tenant_id, "uid": usuario_id, "rid": rol_id, "mid": materia_id, "cid": cohorte_id})
        if row:
            return str(row[0])
        new_id = str(uuid.uuid4())
        _run(conn, """
            INSERT INTO asignaciones (
                id, tenant_id, usuario_id, rol_id,
                materia_id, cohorte_id, carrera_id, responsable_id,
                desde, hasta, comisiones, created_at, updated_at
            ) VALUES (
                :id, :tid, :uid, :rid,
                :mid, :cid, NULL, NULL,
                '2026-03-01', NULL, '{}', now(), now()
            )
        """, {"id": new_id, "tid": tenant_id, "uid": usuario_id, "rid": rol_id, "mid": materia_id, "cid": cohorte_id})
        return new_id

    asig_coord_bdd = get_or_create_asignacion(user_ids["coordinador"], rol_ids["COORDINADOR"], bdd_id, coh_2026_id)
    asig_prof_bdd  = get_or_create_asignacion(user_ids["profesor"],    rol_ids["PROFESOR"],     bdd_id, coh_2026_id)

    if pa_id and "profesorPablo" in user_ids:
        get_or_create_asignacion(user_ids["profesorPablo"], rol_ids["PROFESOR"], pa_id, coh_2026_id)

    if pa_id and "tutor" in user_ids and "TUTOR" in rol_ids:
        get_or_create_asignacion(user_ids["tutor"], rol_ids["TUTOR"], pa_id, coh_2026_id)

    # ── 8. Usuarios alumno ───────────────────────────────────────────────────
    alumno_user_ids: list[str] = []
    if "ALUMNO" in rol_ids:
        for email, nombre, apellidos in ALUMNOS_SEED:
            email_enc   = encrypt_pii(email, enc_key)
            lookup_hash = compute_email_lookup_hash(email)

            # check-before-insert: unique constraint es (tenant_id, email_lookup_hash) desde migration 020
            exists = _get(conn, "SELECT id FROM usuarios WHERE tenant_id = :tid AND email_lookup_hash = :h AND deleted_at IS NULL", {"tid": tenant_id, "h": lookup_hash})
            if exists is None:
                _run(conn, """
                    INSERT INTO usuarios (
                        id, tenant_id, email, email_lookup_hash, password_hash,
                        nombre, apellidos, estado, facturador, created_at, updated_at
                    ) VALUES (
                        :id, :tid, :email, :hash, :pwd,
                        :nombre, :apellidos, 'activo', false, now(), now()
                    )
                """, {
                    "id": str(uuid.uuid4()), "tid": tenant_id,
                    "email": email_enc, "hash": lookup_hash, "pwd": password_hash,
                    "nombre": nombre, "apellidos": apellidos,
                })

            row = _get(conn, "SELECT id FROM usuarios WHERE email_lookup_hash = :h AND deleted_at IS NULL", {"h": lookup_hash})
            if row is None:
                continue
            alumno_uid = str(row[0])
            alumno_user_ids.append(alumno_uid)

            # Rol ALUMNO global (sin materia/cohorte context)
            row_asig = _get(conn, """
                SELECT id FROM asignaciones
                WHERE tenant_id = :tid AND usuario_id = :uid AND rol_id = :rid
                  AND materia_id IS NULL AND cohorte_id IS NULL AND deleted_at IS NULL
            """, {"tid": tenant_id, "uid": alumno_uid, "rid": rol_ids["ALUMNO"]})
            if row_asig is None:
                _run(conn, """
                    INSERT INTO asignaciones (
                        id, tenant_id, usuario_id, rol_id,
                        materia_id, cohorte_id, carrera_id, responsable_id,
                        desde, hasta, comisiones, created_at, updated_at
                    ) VALUES (
                        :id, :tid, :uid, :rid,
                        NULL, NULL, NULL, NULL,
                        '2026-03-01', NULL, '{}', now(), now()
                    )
                """, {"id": str(uuid.uuid4()), "tid": tenant_id, "uid": alumno_uid, "rid": rol_ids["ALUMNO"]})

    # ── 9. Version padrón activa para BDD/2026-S1 ───────────────────────────
    row = _get(conn, """
        SELECT id FROM version_padron
        WHERE tenant_id = :tid AND materia_id = :mid AND cohorte_id = :cid
          AND activa = true AND deleted_at IS NULL
    """, {"tid": tenant_id, "mid": bdd_id, "cid": coh_2026_id})

    if row is None:
        vp_id = str(uuid.uuid4())
        _run(conn, """
            INSERT INTO version_padron (
                id, tenant_id, materia_id, cohorte_id, cargado_por,
                cargado_at, activa, created_at, updated_at
            ) VALUES (
                :id, :tid, :mid, :cid, :cargado,
                now(), true, now(), now()
            )
        """, {"id": vp_id, "tid": tenant_id, "mid": bdd_id, "cid": coh_2026_id, "cargado": user_ids["coordinador"]})

        row = _get(conn, """
            SELECT id FROM version_padron
            WHERE tenant_id = :tid AND materia_id = :mid AND cohorte_id = :cid
              AND activa = true AND deleted_at IS NULL
        """, {"tid": tenant_id, "mid": bdd_id, "cid": coh_2026_id})
        if row is None:
            return

    vp_id = str(row[0])

    # ── 10. Entradas de padrón ───────────────────────────────────────────────
    padron_entry_ids: list[str] = []
    for i, (email, nombre, apellidos) in enumerate(ALUMNOS_SEED):
        email_enc   = encrypt_pii(email, enc_key)
        lookup_hash = compute_email_lookup_hash(email)
        usuario_id  = alumno_user_ids[i] if i < len(alumno_user_ids) else None

        row = _get(conn, """
            SELECT id FROM entrada_padron
            WHERE version_id = :vid AND email_lookup_hash = :h AND deleted_at IS NULL
        """, {"vid": vp_id, "h": lookup_hash})

        if row:
            padron_entry_ids.append(str(row[0]))
            continue

        ep_id = str(uuid.uuid4())
        _run(conn, """
            INSERT INTO entrada_padron (
                id, tenant_id, version_id, usuario_id,
                nombre, apellidos, email, email_lookup_hash,
                comision, created_at, updated_at
            ) VALUES (
                :id, :tid, :vid, :uid,
                :nombre, :apellidos, :email, :hash,
                'A', now(), now()
            )
        """, {
            "id": ep_id, "tid": tenant_id, "vid": vp_id, "uid": usuario_id,
            "nombre": nombre, "apellidos": apellidos,
            "email": email_enc, "hash": lookup_hash,
        })
        padron_entry_ids.append(ep_id)

    # ── 11. Umbral materia (60%) para asignación del PROFESOR en BDD ─────────
    _run(conn, """
        INSERT INTO umbral_materia (
            id, tenant_id, asignacion_id, materia_id,
            umbral_pct, valores_aprobatorios, created_at, updated_at
        ) VALUES (
            :id, :tid, :asig_id, :mid,
            60, '{"Satisfactorio","Supera lo esperado"}', now(), now()
        )
        ON CONFLICT (tenant_id, asignacion_id) DO NOTHING
    """, {"id": str(uuid.uuid4()), "tid": tenant_id, "asig_id": asig_prof_bdd, "mid": bdd_id})

    # ── 12. Calificaciones ───────────────────────────────────────────────────
    for alumno_idx, actividad, nota_textual, aprobado in CALIFICACIONES_SEED:
        if alumno_idx >= len(padron_entry_ids):
            continue
        ep_id = padron_entry_ids[alumno_idx]

        row = _get(conn, """
            SELECT id FROM calificacion
            WHERE tenant_id = :tid AND entrada_padron_id = :ep_id
              AND materia_id = :mid AND asignacion_id = :asig_id
              AND actividad = :actividad AND deleted_at IS NULL
        """, {"tid": tenant_id, "ep_id": ep_id, "mid": bdd_id, "asig_id": asig_prof_bdd, "actividad": actividad})

        if row is None:
            _run(conn, """
                INSERT INTO calificacion (
                    id, tenant_id, entrada_padron_id, materia_id, asignacion_id,
                    actividad, nota_textual, nota_numerica, aprobado,
                    origen, importado_at, created_at, updated_at
                ) VALUES (
                    :id, :tid, :ep_id, :mid, :asig_id,
                    :actividad, :nota, NULL, :aprobado,
                    'Importado', now(), now(), now()
                )
            """, {
                "id": str(uuid.uuid4()), "tid": tenant_id, "ep_id": ep_id,
                "mid": bdd_id, "asig_id": asig_prof_bdd,
                "actividad": actividad, "nota": nota_textual, "aprobado": aprobado,
            })

    # ── 13. Evaluación (coloquio) para BDD/2026-S1 ──────────────────────────
    row = _get(conn, """
        SELECT id FROM evaluacion
        WHERE tenant_id = :tid AND materia_id = :mid AND cohorte_id = :cid
          AND instancia = 'Coloquio Primer Parcial' AND deleted_at IS NULL
    """, {"tid": tenant_id, "mid": bdd_id, "cid": coh_2026_id})

    if row is None:
        eval_id = str(uuid.uuid4())
        _run(conn, """
            INSERT INTO evaluacion (
                id, tenant_id, materia_id, cohorte_id,
                tipo, instancia, dias_disponibles, fecha_inicio, cupos_por_dia,
                created_at, updated_at
            ) VALUES (
                :id, :tid, :mid, :cid,
                'Coloquio', 'Coloquio Primer Parcial', 5, '2026-07-01 09:00:00+00', 4,
                now(), now()
            )
        """, {"id": eval_id, "tid": tenant_id, "mid": bdd_id, "cid": coh_2026_id})

        row = _get(conn, """
            SELECT id FROM evaluacion
            WHERE tenant_id = :tid AND materia_id = :mid AND cohorte_id = :cid
              AND instancia = 'Coloquio Primer Parcial' AND deleted_at IS NULL
        """, {"tid": tenant_id, "mid": bdd_id, "cid": coh_2026_id})
        if row is None:
            return

    eval_id = str(row[0])

    # ── 14. Habilitar alumnos a la evaluación (primeros 3) ──────────────────
    for alumno_uid in alumno_user_ids[:3]:
        _run(conn, """
            INSERT INTO evaluacion_alumno (id, tenant_id, evaluacion_id, alumno_id, created_at, updated_at)
            VALUES (:id, :tid, :eid, :aid, now(), now())
            ON CONFLICT (evaluacion_id, alumno_id) DO NOTHING
        """, {"id": str(uuid.uuid4()), "tid": tenant_id, "eid": eval_id, "aid": alumno_uid})

    # ── 15. Una reserva para el primer alumno ────────────────────────────────
    if alumno_user_ids:
        first_alumno_id = alumno_user_ids[0]
        row = _get(conn, """
            SELECT id FROM reserva_evaluacion
            WHERE tenant_id = :tid AND evaluacion_id = :eid AND alumno_id = :aid
              AND deleted_at IS NULL
        """, {"tid": tenant_id, "eid": eval_id, "aid": first_alumno_id})

        if row is None:
            _run(conn, """
                INSERT INTO reserva_evaluacion (
                    id, tenant_id, evaluacion_id, alumno_id,
                    fecha_hora, estado, created_at, updated_at
                ) VALUES (
                    :id, :tid, :eid, :aid,
                    '2026-07-01 10:00:00+00', 'Activa', now(), now()
                )
            """, {"id": str(uuid.uuid4()), "tid": tenant_id, "eid": eval_id, "aid": first_alumno_id})


def downgrade() -> None:
    # Seed de testing — no tiene downgrade destructivo (append-only).
    pass
