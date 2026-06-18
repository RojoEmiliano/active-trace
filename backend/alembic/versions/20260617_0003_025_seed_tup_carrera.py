"""025 — Seed de segunda carrera y datos ricos para testing.

Agrega datos completos para una segunda carrera (TUP) para poder
probar la vista "materias por carrera" y el monitor de atrasados
con múltiples carreras activas en simultáneo.

Contenido:
  - 1 nueva profesora: Martina López  (profemartina@utn.edu, facturador=True)
  - 1 nueva carrera:   Tecnicatura Universitaria en Programación (TUP)
  - 1 cohorte activa:  TUP-2026-S1
  - 3 nuevas materias: LAB1 (Lab. de Computación I), OOP (Prog. Orientada a Objetos), DB2 (Diseño de BD II)
  - Asignaciones de docentes (con carrera_id):
        Roberto Garcia   → LAB1 / TUP-2026-S1
        Pablo Sanchez    → OOP  / TUP-2026-S1  (también enseña PA en ISI)
        Martina López    → DB2  / TUP-2026-S1
  - FIX: asignaciones de ISI (seed 023) actualizadas con carrera_id para que aparezcan
         en la vista "materias por carrera" de la carrera ISI
  - 6 alumnos TUP (contraseña Admin1234!):
        andres.perez@alumnos.utn.edu       → Andrés   Pérez
        sofia.gomez@alumnos.utn.edu        → Sofía    Gómez
        lucas.hernandez@alumnos.utn.edu    → Lucas    Hernández
        florencia.rodriguez@alumnos.utn.edu→ Florencia Rodríguez
        tomas.lopez@alumnos.utn.edu        → Tomás    López
        emilia.garcia@alumnos.utn.edu      → Emilia   García
  - Padrón + calificaciones (4 TPs × 6 alumnos × 3 materias = 72 calificaciones)
    con perfiles de desempeño variados:
        Andrés:    excelente en DB2, regular en LAB1, atrasado en OOP
        Sofía:     consistente (75%) en las tres
        Lucas:     excelente en OOP, atrasado en LAB1 y DB2
        Florencia: perfecta en LAB1, regular en el resto
        Tomás:     atrasado en las tres (25%)
        Emilia:    top performer (100%) en todo
  - Umbrales 60% para los tres profesores
  - 2 coloquios (OOP y DB2) con algunas reservas

IDEMPOTENTE: ON CONFLICT DO NOTHING + check-before-insert.
Funciona con cualquier ENCRYPTION_KEY del entorno.

Revision ID: d5e6f7a8b9c0
Revises: c2d3e4f5a6b7
Create Date: 2026-06-17
"""
from __future__ import annotations

import os
import sys
import uuid
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "d5e6f7a8b9c0"
down_revision: Union[str, None] = "c2d3e4f5a6b7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

SEED_PASSWORD = "Admin1234!"

NUEVA_PROFESORA = ("profemartina@utn.edu", "Martina", "López", "PROFESOR", True)

ALUMNOS_TUP = [
    ("andres.perez@alumnos.utn.edu",        "Andrés",    "Pérez"),
    ("sofia.gomez@alumnos.utn.edu",          "Sofía",     "Gómez"),
    ("lucas.hernandez@alumnos.utn.edu",      "Lucas",     "Hernández"),
    ("florencia.rodriguez@alumnos.utn.edu",  "Florencia", "Rodríguez"),
    ("tomas.lopez@alumnos.utn.edu",          "Tomás",     "López"),
    ("emilia.garcia@alumnos.utn.edu",        "Emilia",    "García"),
]

# Calificaciones: (alumno_idx, materia_codigo, actividad, nota_textual, aprobado)
# Umbral 60% → atrasado si aprobadas/total < 0.6  (3/4 = 75% OK, 2/4 = 50% ATR)
_S = "Satisfactorio"
_SS = "Supera lo esperado"
_N = "No Satisfactorio"
_NP = "No Presentado"

CALIFICACIONES_TUP = [
    # ── Andrés: LAB1 75%OK  OOP 25%ATR  DB2 100%OK ──────────────────────────
    (0, "LAB1", "TP 1", _S,  True),
    (0, "LAB1", "TP 2", _S,  True),
    (0, "LAB1", "TP 3", _N,  False),
    (0, "LAB1", "TP 4", _S,  True),
    (0, "OOP",  "TP 1", _N,  False),
    (0, "OOP",  "TP 2", _NP, False),
    (0, "OOP",  "TP 3", _S,  True),
    (0, "OOP",  "TP 4", _NP, False),
    (0, "DB2",  "TP 1", _SS, True),
    (0, "DB2",  "TP 2", _SS, True),
    (0, "DB2",  "TP 3", _S,  True),
    (0, "DB2",  "TP 4", _SS, True),
    # ── Sofía: 75% en las tres ────────────────────────────────────────────────
    (1, "LAB1", "TP 1", _S,  True),
    (1, "LAB1", "TP 2", _N,  False),
    (1, "LAB1", "TP 3", _S,  True),
    (1, "LAB1", "TP 4", _S,  True),
    (1, "OOP",  "TP 1", _S,  True),
    (1, "OOP",  "TP 2", _S,  True),
    (1, "OOP",  "TP 3", _NP, False),
    (1, "OOP",  "TP 4", _S,  True),
    (1, "DB2",  "TP 1", _S,  True),
    (1, "DB2",  "TP 2", _NP, False),
    (1, "DB2",  "TP 3", _S,  True),
    (1, "DB2",  "TP 4", _S,  True),
    # ── Lucas: OOP 100%OK  LAB1 25%ATR  DB2 50%ATR ───────────────────────────
    (2, "LAB1", "TP 1", _S,  True),
    (2, "LAB1", "TP 2", _NP, False),
    (2, "LAB1", "TP 3", _N,  False),
    (2, "LAB1", "TP 4", _NP, False),
    (2, "OOP",  "TP 1", _SS, True),
    (2, "OOP",  "TP 2", _SS, True),
    (2, "OOP",  "TP 3", _SS, True),
    (2, "OOP",  "TP 4", _SS, True),
    (2, "DB2",  "TP 1", _S,  True),
    (2, "DB2",  "TP 2", _N,  False),
    (2, "DB2",  "TP 3", _N,  False),
    (2, "DB2",  "TP 4", _S,  True),
    # ── Florencia: LAB1 100%OK  OOP 50%ATR  DB2 75%OK ────────────────────────
    (3, "LAB1", "TP 1", _SS, True),
    (3, "LAB1", "TP 2", _S,  True),
    (3, "LAB1", "TP 3", _SS, True),
    (3, "LAB1", "TP 4", _S,  True),
    (3, "OOP",  "TP 1", _S,  True),
    (3, "OOP",  "TP 2", _NP, False),
    (3, "OOP",  "TP 3", _N,  False),
    (3, "OOP",  "TP 4", _S,  True),
    (3, "DB2",  "TP 1", _S,  True),
    (3, "DB2",  "TP 2", _S,  True),
    (3, "DB2",  "TP 3", _NP, False),
    (3, "DB2",  "TP 4", _SS, True),
    # ── Tomás: atrasado en las tres (25%) ─────────────────────────────────────
    (4, "LAB1", "TP 1", _N,  False),
    (4, "LAB1", "TP 2", _S,  True),
    (4, "LAB1", "TP 3", _NP, False),
    (4, "LAB1", "TP 4", _NP, False),
    (4, "OOP",  "TP 1", _NP, False),
    (4, "OOP",  "TP 2", _S,  True),
    (4, "OOP",  "TP 3", _N,  False),
    (4, "OOP",  "TP 4", _NP, False),
    (4, "DB2",  "TP 1", _N,  False),
    (4, "DB2",  "TP 2", _NP, False),
    (4, "DB2",  "TP 3", _NP, False),
    (4, "DB2",  "TP 4", _S,  True),
    # ── Emilia: top performer (100%) en todo ──────────────────────────────────
    (5, "LAB1", "TP 1", _SS, True),
    (5, "LAB1", "TP 2", _SS, True),
    (5, "LAB1", "TP 3", _SS, True),
    (5, "LAB1", "TP 4", _SS, True),
    (5, "OOP",  "TP 1", _SS, True),
    (5, "OOP",  "TP 2", _SS, True),
    (5, "OOP",  "TP 3", _SS, True),
    (5, "OOP",  "TP 4", _SS, True),
    (5, "DB2",  "TP 1", _SS, True),
    (5, "DB2",  "TP 2", _SS, True),
    (5, "DB2",  "TP 3", _SS, True),
    (5, "DB2",  "TP 4", _SS, True),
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

    # ── 0. Tenant ─────────────────────────────────────────────────────────────
    row = _get(conn, "SELECT id FROM tenants WHERE deleted_at IS NULL ORDER BY created_at LIMIT 1", {})
    if row is None:
        return
    tenant_id = str(row[0])

    # ── 1. Nueva profesora: Martina López ─────────────────────────────────────
    email, nombre, apellidos, rol_nombre, facturador = NUEVA_PROFESORA
    email_enc   = encrypt_pii(email, enc_key)
    lookup_hash = compute_email_lookup_hash(email)
    _run(conn, """
        INSERT INTO usuarios (
            id, tenant_id, email, email_lookup_hash, password_hash,
            nombre, apellidos, estado, facturador, created_at, updated_at
        ) VALUES (
            :id, :tid, :email, :hash, :pwd,
            :nombre, :apellidos, 'activo', :fac, now(), now()
        )
        ON CONFLICT (tenant_id, email_lookup_hash) DO NOTHING
    """, {
        "id": str(uuid.uuid4()), "tid": tenant_id,
        "email": email_enc, "hash": lookup_hash, "pwd": password_hash,
        "nombre": nombre, "apellidos": apellidos, "fac": facturador,
    })

    row = _get(conn, "SELECT id FROM usuarios WHERE email_lookup_hash = :h AND deleted_at IS NULL", {"h": lookup_hash})
    if row is None:
        return
    martina_id = str(row[0])

    # Asignar rol PROFESOR a Martina (asignación base, sin materia/cohorte)
    rol_row = _get(conn, "SELECT id FROM roles WHERE nombre = 'PROFESOR' AND tenant_id = :tid AND deleted_at IS NULL", {"tid": tenant_id})
    if rol_row:
        prof_rol_id = str(rol_row[0])
        _run(conn, """
            INSERT INTO asignaciones (
                id, tenant_id, usuario_id, rol_id, desde, hasta,
                materia_id, carrera_id, cohorte_id, comisiones, responsable_id,
                created_at, updated_at
            ) VALUES (
                gen_random_uuid(), :tid, :uid, :rid, now(), NULL,
                NULL, NULL, NULL, '{}', NULL, now(), now()
            )
            ON CONFLICT DO NOTHING
        """, {"tid": tenant_id, "uid": martina_id, "rid": prof_rol_id})

    # ── 2. Nueva carrera: TUP ─────────────────────────────────────────────────
    _run(conn, """
        INSERT INTO carrera (id, tenant_id, codigo, nombre, estado, created_at, updated_at)
        VALUES (:id, :tid, 'TUP', 'Tecnicatura Universitaria en Programación', 'Activa', now(), now())
        ON CONFLICT (tenant_id, codigo) DO NOTHING
    """, {"id": str(uuid.uuid4()), "tid": tenant_id})

    row = _get(conn, "SELECT id FROM carrera WHERE tenant_id = :tid AND codigo = 'TUP' AND deleted_at IS NULL", {"tid": tenant_id})
    if row is None:
        return
    tup_carrera_id = str(row[0])

    # ── 3. Cohorte TUP-2026-S1 ───────────────────────────────────────────────
    _run(conn, """
        INSERT INTO cohorte (id, tenant_id, carrera_id, nombre, anio, vig_desde, vig_hasta, estado, created_at, updated_at)
        VALUES (:id, :tid, :cid, 'TUP-2026-S1', 2026, '2026-03-01', NULL, 'Activa', now(), now())
        ON CONFLICT (tenant_id, carrera_id, nombre) DO NOTHING
    """, {"id": str(uuid.uuid4()), "tid": tenant_id, "cid": tup_carrera_id})

    row = _get(conn, """
        SELECT id FROM cohorte
        WHERE tenant_id = :tid AND carrera_id = :cid AND nombre = 'TUP-2026-S1' AND deleted_at IS NULL
    """, {"tid": tenant_id, "cid": tup_carrera_id})
    if row is None:
        return
    tup_coh_id = str(row[0])

    # ── 4. Nuevas materias ────────────────────────────────────────────────────
    materias_nuevas = [
        ("LAB1", "Laboratorio de Computación I",   "Troncal"),
        ("OOP",  "Programación Orientada a Objetos", "Troncal"),
        ("DB2",  "Diseño de Bases de Datos II",     "Troncal"),
    ]
    materia_ids: dict[str, str] = {}
    for codigo, nombre_m, categoria in materias_nuevas:
        _run(conn, """
            INSERT INTO materia (id, tenant_id, codigo, nombre, categoria, estado, created_at, updated_at)
            VALUES (:id, :tid, :codigo, :nombre, :categoria, 'Activa', now(), now())
            ON CONFLICT (tenant_id, codigo) DO NOTHING
        """, {"id": str(uuid.uuid4()), "tid": tenant_id, "codigo": codigo, "nombre": nombre_m, "categoria": categoria})

        row = _get(conn, "SELECT id FROM materia WHERE tenant_id = :tid AND codigo = :c AND deleted_at IS NULL", {"tid": tenant_id, "c": codigo})
        if row:
            materia_ids[codigo] = str(row[0])

    if len(materia_ids) < 3:
        return

    # ── 5. Obtener docentes (ya existen de seed 019) ──────────────────────────
    docente_ids: dict[str, str] = {}
    for key, email_d in {
        "roberto": "profesor@utn.edu",
        "pablo":   "profesorPablo@utn.edu",
        "martina": "profemartina@utn.edu",
    }.items():
        h = compute_email_lookup_hash(email_d)
        row = _get(conn, "SELECT id FROM usuarios WHERE email_lookup_hash = :h AND deleted_at IS NULL", {"h": h})
        if row:
            docente_ids[key] = str(row[0])

    if "roberto" not in docente_ids or "pablo" not in docente_ids or "martina" not in docente_ids:
        return

    prof_rol_row = _get(conn, "SELECT id FROM roles WHERE nombre = 'PROFESOR' AND tenant_id = :tid AND deleted_at IS NULL", {"tid": tenant_id})
    if prof_rol_row is None:
        return
    prof_rol_id = str(prof_rol_row[0])

    # ── 6. Asignaciones de docentes en TUP (con carrera_id explícito) ─────────
    def get_or_create_asig_docente(uid: str, rid: str, mid: str, coh_id: str, car_id: str) -> str:
        row = _get(conn, """
            SELECT id FROM asignaciones
            WHERE tenant_id = :tid AND usuario_id = :uid AND rol_id = :rid
              AND materia_id = :mid AND cohorte_id = :cid AND deleted_at IS NULL
        """, {"tid": tenant_id, "uid": uid, "rid": rid, "mid": mid, "cid": coh_id})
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
                :mid, :cid, :car_id, NULL,
                '2026-03-01', NULL, '{}', now(), now()
            )
        """, {"id": new_id, "tid": tenant_id, "uid": uid, "rid": rid,
              "mid": mid, "cid": coh_id, "car_id": car_id})
        return new_id

    asig_roberto_lab1 = get_or_create_asig_docente(
        docente_ids["roberto"], prof_rol_id, materia_ids["LAB1"], tup_coh_id, tup_carrera_id)
    asig_pablo_oop = get_or_create_asig_docente(
        docente_ids["pablo"],   prof_rol_id, materia_ids["OOP"],  tup_coh_id, tup_carrera_id)
    asig_martina_db2 = get_or_create_asig_docente(
        docente_ids["martina"], prof_rol_id, materia_ids["DB2"],  tup_coh_id, tup_carrera_id)

    # ── 7. Fix ISI: actualizar asignaciones de seed 023 con carrera_id ────────
    # Las asignaciones de BDD y PA en ISI fueron creadas sin carrera_id en seed 023.
    # Las actualizamos ahora para que aparezcan en la vista "materias por carrera".
    isi_row = _get(conn, "SELECT id FROM carrera WHERE tenant_id = :tid AND codigo = 'ISI' AND deleted_at IS NULL", {"tid": tenant_id})
    if isi_row:
        isi_carrera_id = str(isi_row[0])
        # Actualiza SOLO asignaciones con materia_id NOT NULL y carrera_id NULL de ISI/2026-S1
        isi_coh_row = _get(conn, """
            SELECT id FROM cohorte
            WHERE tenant_id = :tid AND carrera_id = :cid AND nombre = '2026-S1' AND deleted_at IS NULL
        """, {"tid": tenant_id, "cid": isi_carrera_id})
        if isi_coh_row:
            isi_coh_id = str(isi_coh_row[0])
            _run(conn, """
                UPDATE asignaciones
                SET carrera_id = :car_id, updated_at = now()
                WHERE tenant_id = :tid AND cohorte_id = :coh_id
                  AND materia_id IS NOT NULL AND carrera_id IS NULL
                  AND deleted_at IS NULL
            """, {"car_id": isi_carrera_id, "tid": tenant_id, "coh_id": isi_coh_id})

    # ── 8. Alumnos TUP ────────────────────────────────────────────────────────
    alumno_rol_row = _get(conn, "SELECT id FROM roles WHERE nombre = 'ALUMNO' AND tenant_id = :tid AND deleted_at IS NULL", {"tid": tenant_id})
    alumno_rol_id = str(alumno_rol_row[0]) if alumno_rol_row else None

    alumno_ids: list[str] = []
    for email_a, nombre_a, apellidos_a in ALUMNOS_TUP:
        email_enc   = encrypt_pii(email_a, enc_key)
        lookup_hash = compute_email_lookup_hash(email_a)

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
                ON CONFLICT (tenant_id, email_lookup_hash) DO NOTHING
            """, {
                "id": str(uuid.uuid4()), "tid": tenant_id,
                "email": email_enc, "hash": lookup_hash, "pwd": password_hash,
                "nombre": nombre_a, "apellidos": apellidos_a,
            })

        row = _get(conn, "SELECT id FROM usuarios WHERE email_lookup_hash = :h AND deleted_at IS NULL", {"h": lookup_hash})
        if row is None:
            continue
        alumno_uid = str(row[0])
        alumno_ids.append(alumno_uid)

        # Rol ALUMNO base (sin materia/cohorte)
        if alumno_rol_id:
            _run(conn, """
                INSERT INTO asignaciones (
                    id, tenant_id, usuario_id, rol_id,
                    materia_id, cohorte_id, carrera_id, responsable_id,
                    desde, hasta, comisiones, created_at, updated_at
                ) VALUES (
                    gen_random_uuid(), :tid, :uid, :rid,
                    NULL, NULL, NULL, NULL,
                    '2026-03-01', NULL, '{}', now(), now()
                )
                ON CONFLICT DO NOTHING
            """, {"tid": tenant_id, "uid": alumno_uid, "rid": alumno_rol_id})

    if len(alumno_ids) < 6:
        return

    # ── 9. Versiones de padrón (una por materia × cohorte TUP) ───────────────
    # Necesitamos el id de un coordinador o admin para "cargado_por"
    coord_row = _get(conn, """
        SELECT u.id FROM usuarios u
        JOIN asignaciones a ON a.usuario_id = u.id
        JOIN roles r ON r.id = a.rol_id
        WHERE r.nombre IN ('COORDINADOR', 'ADMIN') AND u.tenant_id = :tid
          AND u.deleted_at IS NULL AND a.deleted_at IS NULL
        LIMIT 1
    """, {"tid": tenant_id})
    cargado_por = str(coord_row[0]) if coord_row else alumno_ids[0]

    vp_ids: dict[str, str] = {}
    for mat_codigo in ["LAB1", "OOP", "DB2"]:
        mid = materia_ids[mat_codigo]
        row = _get(conn, """
            SELECT id FROM version_padron
            WHERE tenant_id = :tid AND materia_id = :mid AND cohorte_id = :cid
              AND activa = true AND deleted_at IS NULL
        """, {"tid": tenant_id, "mid": mid, "cid": tup_coh_id})

        if row is None:
            new_vp = str(uuid.uuid4())
            _run(conn, """
                INSERT INTO version_padron (
                    id, tenant_id, materia_id, cohorte_id, cargado_por,
                    cargado_at, activa, created_at, updated_at
                ) VALUES (
                    :id, :tid, :mid, :cid, :cp, now(), true, now(), now()
                )
            """, {"id": new_vp, "tid": tenant_id, "mid": mid, "cid": tup_coh_id, "cp": cargado_por})

            row = _get(conn, """
                SELECT id FROM version_padron
                WHERE tenant_id = :tid AND materia_id = :mid AND cohorte_id = :cid
                  AND activa = true AND deleted_at IS NULL
            """, {"tid": tenant_id, "mid": mid, "cid": tup_coh_id})

        if row:
            vp_ids[mat_codigo] = str(row[0])

    # ── 10. Entradas de padrón (6 alumnos × 3 materias) ──────────────────────
    ep_ids: dict[tuple[int, str], str] = {}  # (alumno_idx, mat_codigo) → ep_id
    for mat_codigo, vp_id in vp_ids.items():
        for i, (email_a, nombre_a, apellidos_a) in enumerate(ALUMNOS_TUP):
            email_enc   = encrypt_pii(email_a, enc_key)
            lookup_hash = compute_email_lookup_hash(email_a)
            alumno_uid  = alumno_ids[i]

            row = _get(conn, """
                SELECT id FROM entrada_padron
                WHERE version_id = :vid AND email_lookup_hash = :h AND deleted_at IS NULL
            """, {"vid": vp_id, "h": lookup_hash})

            if row is None:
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
                    "id": ep_id, "tid": tenant_id, "vid": vp_id, "uid": alumno_uid,
                    "nombre": nombre_a, "apellidos": apellidos_a,
                    "email": email_enc, "hash": lookup_hash,
                })
                ep_ids[(i, mat_codigo)] = ep_id
            else:
                ep_ids[(i, mat_codigo)] = str(row[0])

    # ── 11. Umbrales 60% para cada profesor ────────────────────────────────────
    for asig_id, mid in [
        (asig_roberto_lab1, materia_ids["LAB1"]),
        (asig_pablo_oop,    materia_ids["OOP"]),
        (asig_martina_db2,  materia_ids["DB2"]),
    ]:
        _run(conn, """
            INSERT INTO umbral_materia (
                id, tenant_id, asignacion_id, materia_id,
                umbral_pct, valores_aprobatorios, created_at, updated_at
            ) VALUES (
                :id, :tid, :asig, :mid,
                60, '{"Satisfactorio","Supera lo esperado"}', now(), now()
            )
            ON CONFLICT (tenant_id, asignacion_id) DO NOTHING
        """, {"id": str(uuid.uuid4()), "tid": tenant_id, "asig": asig_id, "mid": mid})

    # Mapa asignacion por materia (para calificaciones)
    asig_por_materia = {
        "LAB1": asig_roberto_lab1,
        "OOP":  asig_pablo_oop,
        "DB2":  asig_martina_db2,
    }

    # ── 12. Calificaciones ────────────────────────────────────────────────────
    for alumno_idx, mat_codigo, actividad, nota_textual, aprobado in CALIFICACIONES_TUP:
        key = (alumno_idx, mat_codigo)
        if key not in ep_ids:
            continue
        ep_id = ep_ids[key]
        mid   = materia_ids[mat_codigo]
        asig_id = asig_por_materia[mat_codigo]

        row = _get(conn, """
            SELECT id FROM calificacion
            WHERE tenant_id = :tid AND entrada_padron_id = :ep
              AND materia_id = :mid AND asignacion_id = :asig
              AND actividad = :act AND deleted_at IS NULL
        """, {"tid": tenant_id, "ep": ep_id, "mid": mid, "asig": asig_id, "act": actividad})

        if row is None:
            _run(conn, """
                INSERT INTO calificacion (
                    id, tenant_id, entrada_padron_id, materia_id, asignacion_id,
                    actividad, nota_textual, nota_numerica, aprobado,
                    origen, importado_at, created_at, updated_at
                ) VALUES (
                    :id, :tid, :ep, :mid, :asig,
                    :act, :nota, NULL, :aprobado,
                    'Importado', now(), now(), now()
                )
            """, {
                "id": str(uuid.uuid4()), "tid": tenant_id,
                "ep": ep_id, "mid": mid, "asig": asig_id,
                "act": actividad, "nota": nota_textual, "aprobado": aprobado,
            })

    # ── 13. Coloquios (OOP y DB2) ─────────────────────────────────────────────
    coloquios_config = [
        (materia_ids["OOP"],  "Coloquio Primer Parcial OOP",  "2026-07-10 09:00:00+00", 4),
        (materia_ids["DB2"],  "Coloquio Integrador DB2",      "2026-07-15 14:00:00+00", 3),
    ]
    eval_ids: dict[str, str] = {}
    for mid, instancia, fecha_literal, cupos in coloquios_config:
        row = _get(conn, """
            SELECT id FROM evaluacion
            WHERE tenant_id = :tid AND materia_id = :mid AND cohorte_id = :cid
              AND instancia = :inst AND deleted_at IS NULL
        """, {"tid": tenant_id, "mid": mid, "cid": tup_coh_id, "inst": instancia})

        if row is None:
            eid = str(uuid.uuid4())
            # Uso literal de timestamp para evitar problemas de binding con asyncpg
            _run(conn, f"""
                INSERT INTO evaluacion (
                    id, tenant_id, materia_id, cohorte_id,
                    tipo, instancia, dias_disponibles, fecha_inicio, cupos_por_dia,
                    created_at, updated_at
                ) VALUES (
                    :id, :tid, :mid, :cid,
                    'Coloquio', :inst, 5, '{fecha_literal}'::timestamptz, :cupos,
                    now(), now()
                )
            """, {
                "id": eid, "tid": tenant_id, "mid": mid, "cid": tup_coh_id,
                "inst": instancia, "cupos": cupos,
            })
            row = _get(conn, """
                SELECT id FROM evaluacion
                WHERE tenant_id = :tid AND materia_id = :mid AND cohorte_id = :cid
                  AND instancia = :inst AND deleted_at IS NULL
            """, {"tid": tenant_id, "mid": mid, "cid": tup_coh_id, "inst": instancia})

        if row:
            eval_ids[mid] = str(row[0])

    # ── 14. Habilitar alumnos a las evaluaciones ──────────────────────────────
    # OOP: alumnos con % < 60 habilitados (Andrés idx 0, Lucas idx 2, Tomás idx 4)
    # DB2: todos habilitados (Emilia como ejemplo top + los que están mal)
    oop_mid = materia_ids["OOP"]
    db2_mid = materia_ids["DB2"]

    habilitados = {
        oop_mid: [0, 2, 4],          # atrasados en OOP
        db2_mid: [0, 2, 4, 5],       # atrasados en DB2 + Emilia (por aparecer)
    }
    for mid, idxs in habilitados.items():
        if mid not in eval_ids:
            continue
        eid = eval_ids[mid]
        for idx in idxs:
            if idx >= len(alumno_ids):
                continue
            _run(conn, """
                INSERT INTO evaluacion_alumno (id, tenant_id, evaluacion_id, alumno_id, created_at, updated_at)
                VALUES (:id, :tid, :eid, :aid, now(), now())
                ON CONFLICT (evaluacion_id, alumno_id) DO NOTHING
            """, {"id": str(uuid.uuid4()), "tid": tenant_id, "eid": eid, "aid": alumno_ids[idx]})

    # ── 15. Reservas para algunos alumnos ─────────────────────────────────────
    reservas = [
        # (alumno_idx, materia, fecha_hora_literal)
        (0, oop_mid, "2026-07-10 10:00:00+00"),   # Andrés reserva coloquio OOP
        (2, oop_mid, "2026-07-10 11:00:00+00"),   # Lucas reserva coloquio OOP
        (0, db2_mid, "2026-07-15 14:00:00+00"),   # Andrés reserva coloquio DB2
        (5, db2_mid, "2026-07-15 15:00:00+00"),   # Emilia reserva coloquio DB2 (top)
    ]
    for alumno_idx, mid, fecha_hora_literal in reservas:
        if mid not in eval_ids or alumno_idx >= len(alumno_ids):
            continue
        eid = eval_ids[mid]
        aid = alumno_ids[alumno_idx]

        row = _get(conn, """
            SELECT id FROM reserva_evaluacion
            WHERE tenant_id = :tid AND evaluacion_id = :eid AND alumno_id = :aid
              AND deleted_at IS NULL
        """, {"tid": tenant_id, "eid": eid, "aid": aid})

        if row is None:
            _run(conn, f"""
                INSERT INTO reserva_evaluacion (
                    id, tenant_id, evaluacion_id, alumno_id,
                    fecha_hora, estado, created_at, updated_at
                ) VALUES (
                    :id, :tid, :eid, :aid,
                    '{fecha_hora_literal}'::timestamptz, 'Activa', now(), now()
                )
            """, {"id": str(uuid.uuid4()), "tid": tenant_id, "eid": eid, "aid": aid})


def downgrade() -> None:
    # Seed de testing — no tiene downgrade destructivo (append-only).
    pass
