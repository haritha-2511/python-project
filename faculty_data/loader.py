"""Puts the faculty data into the database.

It runs ONCE per database (recorded in the seed_log table), so faculty that
the admin deletes or edits later are not brought back on the next start.
Faculty whose email is already in the database are skipped.
"""
from werkzeug.security import generate_password_hash

from .faculty import DEFAULT_PASSWORD, FACULTY
from .leaves import LEAVES

SEED_NAME = "faculty_data"


def load_faculty_data(conn):
    conn.execute("CREATE TABLE IF NOT EXISTS seed_log (name TEXT PRIMARY KEY, done_at TEXT DEFAULT CURRENT_TIMESTAMP)")
    if conn.execute("SELECT 1 FROM seed_log WHERE name = ?", (SEED_NAME,)).fetchone():
        return

    subject_id = {r["code"]: r["id"] for r in conn.execute("SELECT id, code FROM subjects")}
    password_hash = generate_password_hash(DEFAULT_PASSWORD)

    for name, email, department, designation, max_hours, codes in FACULTY:
        if conn.execute("SELECT 1 FROM faculty WHERE lower(email) = lower(?)", (email,)).fetchone():
            continue
        cur = conn.execute("""INSERT INTO faculty (name, email, department, designation, max_periods)
                              VALUES (?, ?, ?, ?, ?)""", (name, email, department, designation, max_hours))
        faculty_id = cur.lastrowid
        conn.execute("UPDATE faculty SET faculty_code = ? WHERE id = ?", (f"F{faculty_id:03d}", faculty_id))
        for code in codes:
            conn.execute("INSERT OR IGNORE INTO faculty_subjects (faculty_id, subject_id) VALUES (?, ?)",
                         (faculty_id, subject_id[code]))
        conn.execute("INSERT OR IGNORE INTO users (username, password_hash, role, faculty_id) "
                     "VALUES (?, ?, 'faculty', ?)", (email, password_hash, faculty_id))

    for email, date, reason in LEAVES:
        conn.execute("""INSERT OR IGNORE INTO leaves (faculty_id, date, reason)
                        SELECT id, ?, ? FROM faculty WHERE lower(email) = lower(?)""", (date, reason, email))

    conn.execute("INSERT INTO seed_log (name) VALUES (?)", (SEED_NAME,))
