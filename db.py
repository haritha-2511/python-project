"""
Shared SQLite helper.
Changing tables here affects everyone -> do it through a Pull Request that all members review.
"""
import os
import sqlite3
from contextlib import closing
from pathlib import Path

DEFAULT_DB_PATH = Path(__file__).parent / "timetable.db"

# Kept for older code that imports DB_PATH directly.
DB_PATH = DEFAULT_DB_PATH


def db_path():
    """Database file to use. Tests point TIMETABLE_DB_PATH at a temporary file."""
    return os.environ.get("TIMETABLE_DB_PATH") or str(DEFAULT_DB_PATH)


SCHEMA = """
CREATE TABLE IF NOT EXISTS faculty (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    faculty_code  TEXT UNIQUE,
    name          TEXT NOT NULL,
    department    TEXT NOT NULL,
    max_periods   INTEGER NOT NULL DEFAULT 16,
    email         TEXT NOT NULL DEFAULT '',
    designation   TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS subjects (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    code            TEXT NOT NULL UNIQUE,
    name            TEXT NOT NULL,
    department      TEXT NOT NULL,
    theory_periods  INTEGER NOT NULL DEFAULT 0,   -- L (+ T) periods per week
    lab_periods     INTEGER NOT NULL DEFAULT 0,   -- P periods per week
    lab_type        TEXT NOT NULL DEFAULT 'NONE'  -- which kind of lab is needed
);

CREATE TABLE IF NOT EXISTS rooms (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    name       TEXT NOT NULL UNIQUE,
    room_type  TEXT NOT NULL CHECK (room_type IN ('Classroom', 'Lab')),
    lab_uses   TEXT NOT NULL DEFAULT '',          -- e.g. 'PHYSICS,CHEMISTRY'
    capacity   INTEGER NOT NULL DEFAULT 60,
    building   TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS sections (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    name          TEXT NOT NULL UNIQUE,           -- e.g. 'CSE-A'
    department    TEXT NOT NULL,
    year          INTEGER NOT NULL DEFAULT 1,
    home_room_id  INTEGER REFERENCES rooms(id),
    strength      INTEGER NOT NULL DEFAULT 60     -- number of students
);

-- which subjects each section studies (fixed)
CREATE TABLE IF NOT EXISTS section_subjects (
    section_id  INTEGER NOT NULL REFERENCES sections(id) ON DELETE CASCADE,
    subject_id  INTEGER NOT NULL REFERENCES subjects(id),
    PRIMARY KEY (section_id, subject_id)
);

-- which subjects a faculty member is able to teach (entered by admin)
CREATE TABLE IF NOT EXISTS faculty_subjects (
    faculty_id  INTEGER NOT NULL REFERENCES faculty(id)  ON DELETE CASCADE,
    subject_id  INTEGER NOT NULL REFERENCES subjects(id) ON DELETE CASCADE,
    PRIMARY KEY (faculty_id, subject_id)
);

-- automatic faculty-subject allocation result (one faculty per section + subject)
CREATE TABLE IF NOT EXISTS allocations (
    section_id  INTEGER NOT NULL REFERENCES sections(id) ON DELETE CASCADE,
    subject_id  INTEGER NOT NULL REFERENCES subjects(id) ON DELETE CASCADE,
    faculty_id  INTEGER NOT NULL REFERENCES faculty(id)  ON DELETE CASCADE,
    PRIMARY KEY (section_id, subject_id)
);

-- filled by the timetable module (Member 3) and by manual edits from the
-- Timetable Builder page
CREATE TABLE IF NOT EXISTS timetable (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    day         TEXT NOT NULL,
    slot        INTEGER NOT NULL,                 -- 1..7
    subject_id  INTEGER,
    faculty_id  INTEGER,
    room_id     INTEGER,
    section_id  INTEGER,
    slot_type   TEXT NOT NULL DEFAULT 'Theory'    -- 'Theory' or 'Lab'
);

-- login accounts. Faculty accounts point to their faculty row.
CREATE TABLE IF NOT EXISTS users (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    username       TEXT NOT NULL UNIQUE COLLATE NOCASE,
    password_hash  TEXT NOT NULL,
    role           TEXT NOT NULL CHECK (role IN ('admin', 'faculty')),
    faculty_id     INTEGER REFERENCES faculty(id) ON DELETE CASCADE
);

-- staff leave for one date.
-- (substitutes is an old column, no longer used: cover is in the substitutions table)
CREATE TABLE IF NOT EXISTS leaves (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    faculty_id   INTEGER NOT NULL REFERENCES faculty(id) ON DELETE CASCADE,
    date         TEXT NOT NULL,                   -- YYYY-MM-DD
    reason       TEXT NOT NULL,
    substitutes  TEXT NOT NULL DEFAULT '[]',
    created_at   TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (faculty_id, date)
);

-- who covers a class while its teacher is on leave.
-- A class is found by section + period on that date (not by timetable id),
-- so the cover still points to the right class after the timetable is generated again.
CREATE TABLE IF NOT EXISTS substitutions (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    leave_id       INTEGER NOT NULL REFERENCES leaves(id)   ON DELETE CASCADE,
    date           TEXT NOT NULL,                 -- same as the leave date
    slot           INTEGER NOT NULL,              -- period 1..7
    section_id     INTEGER NOT NULL REFERENCES sections(id) ON DELETE CASCADE,
    substitute_id  INTEGER NOT NULL REFERENCES faculty(id)  ON DELETE CASCADE,
    UNIQUE (leave_id, slot, section_id),          -- one substitute per class
    UNIQUE (date, slot, substitute_id)            -- a substitute covers one class at a time
);
"""

# Columns added after the first version of the schema. An existing
# timetable.db already has these tables, so CREATE TABLE IF NOT EXISTS will not
# add the columns. add_missing_columns() adds them with ALTER TABLE.
NEW_COLUMNS = {
    "faculty": [("email", "TEXT NOT NULL DEFAULT ''"),
                ("designation", "TEXT NOT NULL DEFAULT ''")],
    "rooms": [("capacity", "INTEGER NOT NULL DEFAULT 60"),
              ("building", "TEXT NOT NULL DEFAULT ''")],
    "sections": [("strength", "INTEGER NOT NULL DEFAULT 60")],
    "timetable": [("slot_type", "TEXT NOT NULL DEFAULT 'Theory'")],
}


def get_db():
    conn = sqlite3.connect(db_path())
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def add_missing_columns(conn):
    for table, columns in NEW_COLUMNS.items():
        existing = {row["name"] for row in conn.execute(f"PRAGMA table_info({table})")}
        for name, definition in columns:
            if name in existing:
                continue
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {name} {definition}")
            if table == "timetable" and name == "slot_type":
                # Old rows: a class held in a lab room was a lab period.
                conn.execute("""UPDATE timetable SET slot_type = 'Lab'
                                WHERE room_id IN (SELECT id FROM rooms WHERE room_type = 'Lab')""")


def move_old_substitutes(conn):
    """Older versions kept substitutes as JSON inside leaves.substitutes, pointing at
    timetable ids. Copy them into the substitutions table (if that class still exists)."""
    import json
    for leave in conn.execute("SELECT id, date, substitutes FROM leaves WHERE substitutes NOT IN ('', '[]')").fetchall():
        for item in json.loads(leave["substitutes"] or "[]"):
            row = conn.execute("SELECT section_id, slot FROM timetable WHERE id = ?",
                               (item.get("timetableId"),)).fetchone()
            if row and item.get("substituteId"):
                conn.execute("""INSERT OR IGNORE INTO substitutions (leave_id, date, slot, section_id, substitute_id)
                                VALUES (?, ?, ?, ?, ?)""",
                             (leave["id"], leave["date"], row["slot"], row["section_id"], item["substituteId"]))
        conn.execute("UPDATE leaves SET substitutes = '[]' WHERE id = ?", (leave["id"],))


def init_db():
    from faculty_data import load_faculty_data          # staff, their subjects, logins, leave
    from seed_data import seed_demo_users, seed_fixed_data  # fixed college data (owned by Member 2)

    with closing(get_db()) as conn:
        conn.executescript(SCHEMA)
        add_missing_columns(conn)
        move_old_substitutes(conn)
        seed_fixed_data(conn)
        seed_demo_users(conn)
        load_faculty_data(conn)
        conn.commit()
