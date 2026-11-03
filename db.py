import sqlite3
import os
import sys

if getattr(sys, 'frozen', False):
    APP_DIR = os.path.dirname(sys.executable)
else:
    APP_DIR = os.path.dirname(os.path.abspath(__file__))

DB_PATH = os.path.join(APP_DIR, "organizador_salas.db")


def _get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    conn = _get_conn()

    conn.executescript("""
        CREATE TABLE IF NOT EXISTS subjects (
            id   INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE
        );
        CREATE TABLE IF NOT EXISTS teachers (
            id      INTEGER PRIMARY KEY AUTOINCREMENT,
            name    TEXT NOT NULL,
            subject TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS classrooms (
            id   INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS tests (
            id        INTEGER PRIMARY KEY AUTOINCREMENT,
            date      TEXT NOT NULL,
            time_slot TEXT NOT NULL,
            subject   TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS assignments (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            test_id       INTEGER NOT NULL UNIQUE,
            supervisor_id INTEGER,
            helper_id     INTEGER,
            FOREIGN KEY (test_id)       REFERENCES tests(id),
            FOREIGN KEY (supervisor_id) REFERENCES teachers(id),
            FOREIGN KEY (helper_id)     REFERENCES teachers(id)
        );
        CREATE TABLE IF NOT EXISTS classroom_teachers (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            test_id      INTEGER NOT NULL,
            classroom_id INTEGER NOT NULL,
            teacher_id   INTEGER,
            UNIQUE(test_id, classroom_id),
            FOREIGN KEY (test_id)      REFERENCES tests(id),
            FOREIGN KEY (classroom_id) REFERENCES classrooms(id),
            FOREIGN KEY (teacher_id)   REFERENCES teachers(id)
        );
        CREATE TABLE IF NOT EXISTS unavailability (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            teacher_id INTEGER NOT NULL,
            date       TEXT NOT NULL,
            time_slot  TEXT NOT NULL,
            UNIQUE(teacher_id, date, time_slot),
            FOREIGN KEY (teacher_id) REFERENCES teachers(id)
        );
        CREATE TABLE IF NOT EXISTS time_slots (
            id    INTEGER PRIMARY KEY AUTOINCREMENT,
            label TEXT NOT NULL UNIQUE,
            sort_order INTEGER NOT NULL DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS classroom_unavailability (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            teacher_id   INTEGER NOT NULL,
            classroom_id INTEGER NOT NULL,
            UNIQUE(teacher_id, classroom_id),
            FOREIGN KEY (teacher_id)   REFERENCES teachers(id),
            FOREIGN KEY (classroom_id) REFERENCES classrooms(id)
        );
    """)

    # Migrate old schema: tests used to carry classroom_id
    col_names = [r[1] for r in conn.execute("PRAGMA table_info(tests)").fetchall()]
    if "classroom_id" in col_names:
        conn.execute("PRAGMA foreign_keys = OFF")
        old = conn.execute("SELECT id, classroom_id FROM tests").fetchall()
        for t in old:
            if t[1]:
                conn.execute(
                    "INSERT OR IGNORE INTO classroom_teachers (test_id, classroom_id) VALUES (?, ?)",
                    (t[0], t[1]),
                )
        conn.execute("ALTER TABLE tests RENAME TO _tests_old")
        conn.execute("""
            CREATE TABLE tests (
                id        INTEGER PRIMARY KEY AUTOINCREMENT,
                date      TEXT NOT NULL,
                time_slot TEXT NOT NULL,
                subject   TEXT NOT NULL
            )
        """)
        conn.execute(
            "INSERT INTO tests (id, date, time_slot, subject) "
            "SELECT id, date, time_slot, subject FROM _tests_old"
        )
        conn.execute("DROP TABLE _tests_old")
        conn.execute("PRAGMA foreign_keys = ON")

    # Seed default subjects if the table is still empty
    if not conn.execute("SELECT 1 FROM subjects LIMIT 1").fetchone():
        defaults = [
            "Artes", "Biologia", "Física", "Filosofia", "Geografia",
            "História", "Inglês", "Matemática", "Português",
            "Química", "Redação", "Sociologia",
        ]
        conn.executemany("INSERT OR IGNORE INTO subjects (name) VALUES (?)",
                         [(s,) for s in defaults])

    # Seed default time slots if the table is still empty
    if not conn.execute("SELECT 1 FROM time_slots LIMIT 1").fetchone():
        defaults = ["07:30 – 09:30", "10:00 – 12:00"]
        conn.executemany(
            "INSERT OR IGNORE INTO time_slots (label, sort_order) VALUES (?, ?)",
            [(s, i) for i, s in enumerate(defaults)],
        )

    conn.commit()
    conn.close()


# ── Subjects ──────────────────────────────────────────────────────────────────

def get_subjects():
    conn = _get_conn()
    rows = conn.execute("SELECT * FROM subjects ORDER BY name").fetchall()
    conn.close()
    return [dict(r) for r in rows]


def add_subject(name):
    conn = _get_conn()
    try:
        conn.execute("INSERT INTO subjects (name) VALUES (?)", (name,))
        conn.commit()
    except Exception:
        pass  # UNIQUE constraint: name already exists
    conn.close()


def remove_subject(subject_id):
    conn = _get_conn()
    conn.execute("DELETE FROM subjects WHERE id = ?", (subject_id,))
    conn.commit()
    conn.close()


def update_subject(subject_id, name):
    conn = _get_conn()
    conn.execute("UPDATE subjects SET name = ? WHERE id = ?", (name, subject_id))
    conn.commit()
    conn.close()


# ── Time slots ───────────────────────────────────────────────────────────────

def get_time_slots():
    conn = _get_conn()
    rows = conn.execute("SELECT * FROM time_slots ORDER BY sort_order, label").fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_time_slot_labels():
    return [r["label"] for r in get_time_slots()]


def add_time_slot(label):
    conn = _get_conn()
    try:
        max_order = conn.execute("SELECT COALESCE(MAX(sort_order)+1, 0) FROM time_slots").fetchone()[0]
        conn.execute("INSERT INTO time_slots (label, sort_order) VALUES (?, ?)", (label, max_order))
        conn.commit()
    except Exception:
        pass  # UNIQUE constraint
    conn.close()


def remove_time_slot(slot_id):
    conn = _get_conn()
    conn.execute("DELETE FROM time_slots WHERE id = ?", (slot_id,))
    conn.commit()
    conn.close()


def update_time_slot(slot_id, label):
    conn = _get_conn()
    try:
        conn.execute("UPDATE time_slots SET label = ? WHERE id = ?", (label, slot_id))
        conn.commit()
    except Exception:
        pass  # UNIQUE constraint
    conn.close()


def reorder_time_slot(slot_id, direction):
    """Move a time slot up (-1) or down (+1) in sort order."""
    conn = _get_conn()
    slots = conn.execute("SELECT id, sort_order FROM time_slots ORDER BY sort_order, label").fetchall()
    ids = [r["id"] for r in slots]
    if slot_id not in ids:
        conn.close()
        return
    idx = ids.index(slot_id)
    swap_idx = idx + direction
    if swap_idx < 0 or swap_idx >= len(ids):
        conn.close()
        return
    id_a, ord_a = slots[idx]["id"],      slots[idx]["sort_order"]
    id_b, ord_b = slots[swap_idx]["id"], slots[swap_idx]["sort_order"]
    if ord_a == ord_b:
        ord_b = ord_a + direction
    conn.execute("UPDATE time_slots SET sort_order = ? WHERE id = ?", (ord_b, id_a))
    conn.execute("UPDATE time_slots SET sort_order = ? WHERE id = ?", (ord_a, id_b))
    conn.commit()
    conn.close()


# ── Teachers ──────────────────────────────────────────────────────────────────

def get_teachers():
    conn = _get_conn()
    rows = conn.execute("SELECT * FROM teachers ORDER BY name").fetchall()
    conn.close()
    return [dict(r) for r in rows]


def add_teacher(name, subject):
    conn = _get_conn()
    conn.execute("INSERT INTO teachers (name, subject) VALUES (?, ?)", (name, subject))
    conn.commit()
    conn.close()


def remove_teacher(teacher_id):
    conn = _get_conn()
    conn.execute("DELETE FROM unavailability WHERE teacher_id = ?", (teacher_id,))
    conn.execute("DELETE FROM classroom_unavailability WHERE teacher_id = ?", (teacher_id,))
    conn.execute("UPDATE assignments SET supervisor_id = NULL WHERE supervisor_id = ?", (teacher_id,))
    conn.execute("UPDATE assignments SET helper_id = NULL WHERE helper_id = ?", (teacher_id,))
    conn.execute("UPDATE classroom_teachers SET teacher_id = NULL WHERE teacher_id = ?", (teacher_id,))
    conn.execute("DELETE FROM teachers WHERE id = ?", (teacher_id,))
    conn.commit()
    conn.close()


def update_teacher(teacher_id, name, subject):
    conn = _get_conn()
    conn.execute("UPDATE teachers SET name = ?, subject = ? WHERE id = ?",
                 (name, subject, teacher_id))
    conn.commit()
    conn.close()


# ── Classrooms ────────────────────────────────────────────────────────────────

def get_classrooms():
    conn = _get_conn()
    rows = conn.execute("SELECT * FROM classrooms ORDER BY name").fetchall()
    conn.close()
    return [dict(r) for r in rows]


def add_classroom(name):
    conn = _get_conn()
    conn.execute("INSERT INTO classrooms (name) VALUES (?)", (name,))
    conn.commit()
    conn.close()


def remove_classroom(classroom_id):
    conn = _get_conn()
    conn.execute("DELETE FROM classroom_teachers WHERE classroom_id = ?", (classroom_id,))
    conn.execute("DELETE FROM classroom_unavailability WHERE classroom_id = ?", (classroom_id,))
    conn.execute("DELETE FROM classrooms WHERE id = ?", (classroom_id,))
    conn.commit()
    conn.close()


def update_classroom(classroom_id, name):
    conn = _get_conn()
    conn.execute("UPDATE classrooms SET name = ? WHERE id = ?", (name, classroom_id))
    conn.commit()
    conn.close()


# ── Tests ─────────────────────────────────────────────────────────────────────

def add_test(date_str, time_slot, subject):
    conn = _get_conn()
    cursor = conn.execute(
        "INSERT INTO tests (date, time_slot, subject) VALUES (?, ?, ?)",
        (date_str, time_slot, subject),
    )
    test_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return test_id


def remove_test(test_id):
    conn = _get_conn()
    conn.execute("DELETE FROM classroom_teachers WHERE test_id = ?", (test_id,))
    conn.execute("DELETE FROM assignments WHERE test_id = ?", (test_id,))
    conn.execute("DELETE FROM tests WHERE id = ?", (test_id,))
    conn.commit()
    conn.close()


def get_tests_for_cell(date_str, time_slot):
    conn = _get_conn()
    tests = conn.execute("""
        SELECT t.id, t.subject,
               a.supervisor_id, a.helper_id,
               sup.name AS supervisor_name,
               hlp.name AS helper_name
        FROM tests t
        LEFT JOIN assignments a   ON t.id = a.test_id
        LEFT JOIN teachers sup    ON a.supervisor_id = sup.id
        LEFT JOIN teachers hlp    ON a.helper_id     = hlp.id
        WHERE t.date = ? AND t.time_slot = ?
    """, (date_str, time_slot)).fetchall()

    result = []
    for t in tests:
        row = dict(t)
        ct = conn.execute("""
            SELECT c.id AS classroom_id, c.name AS classroom_name,
                   ct.teacher_id, tch.name AS teacher_name
            FROM classrooms c
            LEFT JOIN classroom_teachers ct  ON ct.classroom_id = c.id AND ct.test_id = ?
            LEFT JOIN teachers tch           ON ct.teacher_id   = tch.id
            ORDER BY c.name
        """, (row["id"],)).fetchall()
        row["classroom_teachers"] = [dict(r) for r in ct]
        result.append(row)

    conn.close()
    return result


def get_tests_for_week(week_start_str, week_end_str):
    conn = _get_conn()
    tests = conn.execute("""
        SELECT t.id, t.date, t.time_slot, t.subject,
               sup.name AS supervisor_name,
               hlp.name AS helper_name
        FROM tests t
        LEFT JOIN assignments a ON t.id = a.test_id
        LEFT JOIN teachers sup  ON a.supervisor_id = sup.id
        LEFT JOIN teachers hlp  ON a.helper_id     = hlp.id
        WHERE t.date >= ? AND t.date <= ?
    """, (week_start_str, week_end_str)).fetchall()

    test_ids = [t["id"] for t in tests]
    ct_map = {}
    if test_ids:
        ph = ",".join("?" * len(test_ids))
        ct_rows = conn.execute(f"""
            SELECT ct.test_id, c.name AS classroom_name, tch.name AS teacher_name
            FROM classroom_teachers ct
            JOIN classrooms c       ON ct.classroom_id = c.id
            LEFT JOIN teachers tch  ON ct.teacher_id   = tch.id
            WHERE ct.test_id IN ({ph})
            ORDER BY c.name
        """, test_ids).fetchall()
        for r in ct_rows:
            ct_map.setdefault(r["test_id"], []).append(dict(r))

    conn.close()
    result = []
    for t in tests:
        d = dict(t)
        d["classroom_teachers"] = ct_map.get(t["id"], [])
        result.append(d)
    return result


# ── Classroom-teacher assignments ─────────────────────────────────────────────

def get_classroom_teachers(test_id):
    """Return all classrooms with their assigned teacher (or None) for a test."""
    conn = _get_conn()
    rows = conn.execute("""
        SELECT c.id AS classroom_id, c.name AS classroom_name,
               ct.teacher_id, tch.name AS teacher_name
        FROM classrooms c
        LEFT JOIN classroom_teachers ct ON ct.classroom_id = c.id AND ct.test_id = ?
        LEFT JOIN teachers tch          ON ct.teacher_id   = tch.id
        ORDER BY c.name
    """, (test_id,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_classroom_counts_for_week(week_start_str, week_end_str):
    """Return {teacher_id: count} of all assignments in the week (fiscal + banca + apoio)."""
    conn = _get_conn()
    rows = conn.execute("""
        SELECT teacher_id, COUNT(*) AS cnt FROM (
            SELECT ct.teacher_id
            FROM classroom_teachers ct
            JOIN tests t ON ct.test_id = t.id
            WHERE t.date >= ? AND t.date <= ? AND ct.teacher_id IS NOT NULL
            UNION ALL
            SELECT a.supervisor_id AS teacher_id
            FROM assignments a
            JOIN tests t ON a.test_id = t.id
            WHERE t.date >= ? AND t.date <= ? AND a.supervisor_id IS NOT NULL
            UNION ALL
            SELECT a.helper_id AS teacher_id
            FROM assignments a
            JOIN tests t ON a.test_id = t.id
            WHERE t.date >= ? AND t.date <= ? AND a.helper_id IS NOT NULL
        )
        GROUP BY teacher_id
    """, (week_start_str, week_end_str,
          week_start_str, week_end_str,
          week_start_str, week_end_str)).fetchall()
    conn.close()
    return {r["teacher_id"]: r["cnt"] for r in rows}


def set_classroom_teacher(test_id, classroom_id, teacher_id):
    conn = _get_conn()
    conn.execute("""
        INSERT INTO classroom_teachers (test_id, classroom_id, teacher_id)
        VALUES (?, ?, ?)
        ON CONFLICT(test_id, classroom_id) DO UPDATE SET teacher_id = excluded.teacher_id
    """, (test_id, classroom_id, teacher_id))
    conn.commit()
    conn.close()


# ── Assignments (supervisor / helper) ─────────────────────────────────────────

def set_assignment(test_id, supervisor_id, helper_id):
    conn = _get_conn()
    conn.execute("""
        INSERT INTO assignments (test_id, supervisor_id, helper_id)
        VALUES (?, ?, ?)
        ON CONFLICT(test_id) DO UPDATE SET
            supervisor_id = excluded.supervisor_id,
            helper_id     = excluded.helper_id
    """, (test_id, supervisor_id, helper_id))
    conn.commit()
    conn.close()


def update_supervisor(test_id, supervisor_id):
    conn = _get_conn()
    if not conn.execute(
        "UPDATE assignments SET supervisor_id = ? WHERE test_id = ?",
        (supervisor_id, test_id),
    ).rowcount:
        conn.execute(
            "INSERT INTO assignments (test_id, supervisor_id, helper_id) VALUES (?, ?, NULL)",
            (test_id, supervisor_id),
        )
    conn.commit()
    conn.close()


def update_helper(test_id, helper_id):
    conn = _get_conn()
    if not conn.execute(
        "UPDATE assignments SET helper_id = ? WHERE test_id = ?",
        (helper_id, test_id),
    ).rowcount:
        conn.execute(
            "INSERT INTO assignments (test_id, supervisor_id, helper_id) VALUES (?, NULL, ?)",
            (test_id, helper_id),
        )
    conn.commit()
    conn.close()


# ── Unavailability ────────────────────────────────────────────────────────────

def get_unavailable_teacher_ids(date_str, time_slot):
    conn = _get_conn()
    rows = conn.execute(
        "SELECT teacher_id FROM unavailability WHERE date = ? AND time_slot = ?",
        (date_str, time_slot),
    ).fetchall()
    conn.close()
    return {r["teacher_id"] for r in rows}


def get_assigned_teacher_ids(date_str, time_slot, exclude_test_id=None):
    conn = _get_conn()

    extra = " AND t.id != ?" if exclude_test_id is not None else ""
    params = [date_str, time_slot] + ([exclude_test_id] if exclude_test_id is not None else [])

    rows = conn.execute(f"""
        SELECT a.supervisor_id, a.helper_id
        FROM tests t JOIN assignments a ON t.id = a.test_id
        WHERE t.date = ? AND t.time_slot = ?{extra}
    """, params).fetchall()

    ids: set = set()
    for r in rows:
        if r["supervisor_id"]: ids.add(r["supervisor_id"])
        if r["helper_id"]:     ids.add(r["helper_id"])

    rows2 = conn.execute(f"""
        SELECT ct.teacher_id
        FROM tests t JOIN classroom_teachers ct ON t.id = ct.test_id
        WHERE t.date = ? AND t.time_slot = ? AND ct.teacher_id IS NOT NULL{extra}
    """, params).fetchall()
    for r in rows2:
        ids.add(r["teacher_id"])

    conn.close()
    return ids


def get_teacher_ids_in_classroom_on_date(date_str, classroom_id, exclude_test_id=None):
    """Return ids of teachers already fiscalizing this classroom on this date."""
    conn = _get_conn()
    extra = " AND t.id != ?" if exclude_test_id is not None else ""
    params = [date_str, classroom_id] + ([exclude_test_id] if exclude_test_id is not None else [])
    rows = conn.execute(f"""
        SELECT ct.teacher_id
        FROM tests t JOIN classroom_teachers ct ON t.id = ct.test_id
        WHERE t.date = ? AND ct.classroom_id = ? AND ct.teacher_id IS NOT NULL{extra}
    """, params).fetchall()
    conn.close()
    return {r["teacher_id"] for r in rows}


def get_teacher_assignment_slots(teacher_id):
    """Return all distinct (date, time_slot) pairs where teacher holds any role."""
    conn = _get_conn()
    rows = conn.execute("""
        SELECT DISTINCT t.date, t.time_slot
        FROM tests t JOIN assignments a ON t.id = a.test_id
        WHERE a.supervisor_id = ? OR a.helper_id = ?
        UNION
        SELECT DISTINCT t.date, t.time_slot
        FROM tests t JOIN classroom_teachers ct ON t.id = ct.test_id
        WHERE ct.teacher_id = ?
    """, (teacher_id, teacher_id, teacher_id)).fetchall()
    conn.close()
    return [(r["date"], r["time_slot"]) for r in rows]


def get_teacher_unavailability_for_week(teacher_id, week_start_str, week_end_str):
    conn = _get_conn()
    rows = conn.execute(
        "SELECT date, time_slot FROM unavailability "
        "WHERE teacher_id = ? AND date >= ? AND date <= ?",
        (teacher_id, week_start_str, week_end_str),
    ).fetchall()
    conn.close()
    return [(r["date"], r["time_slot"]) for r in rows]


def toggle_unavailability(teacher_id, date_str, time_slot):
    conn = _get_conn()
    existing = conn.execute(
        "SELECT id FROM unavailability WHERE teacher_id = ? AND date = ? AND time_slot = ?",
        (teacher_id, date_str, time_slot),
    ).fetchone()
    if existing:
        conn.execute("DELETE FROM unavailability WHERE id = ?", (existing["id"],))
        result = False
    else:
        conn.execute(
            "INSERT INTO unavailability (teacher_id, date, time_slot) VALUES (?, ?, ?)",
            (teacher_id, date_str, time_slot),
        )
        result = True
    conn.commit()
    conn.close()
    return result


# ── Classroom availability (which rooms a teacher can fiscalize) ────────────

def get_teacher_unavailable_classroom_ids(teacher_id):
    conn = _get_conn()
    rows = conn.execute(
        "SELECT classroom_id FROM classroom_unavailability WHERE teacher_id = ?",
        (teacher_id,),
    ).fetchall()
    conn.close()
    return {r["classroom_id"] for r in rows}


def get_unavailable_teacher_ids_for_classroom(classroom_id):
    conn = _get_conn()
    rows = conn.execute(
        "SELECT teacher_id FROM classroom_unavailability WHERE classroom_id = ?",
        (classroom_id,),
    ).fetchall()
    conn.close()
    return {r["teacher_id"] for r in rows}


def toggle_classroom_availability(teacher_id, classroom_id):
    conn = _get_conn()
    existing = conn.execute(
        "SELECT id FROM classroom_unavailability WHERE teacher_id = ? AND classroom_id = ?",
        (teacher_id, classroom_id),
    ).fetchone()
    if existing:
        conn.execute("DELETE FROM classroom_unavailability WHERE id = ?", (existing["id"],))
        result = True  # now available
    else:
        conn.execute(
            "INSERT INTO classroom_unavailability (teacher_id, classroom_id) VALUES (?, ?)",
            (teacher_id, classroom_id),
        )
        result = False  # now unavailable
    conn.commit()
    conn.close()
    return result
