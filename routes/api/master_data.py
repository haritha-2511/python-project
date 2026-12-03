"""Faculty, subjects, rooms and sections: list / add / edit / delete.

Used by manage-faculty.html, manage-subjects.html, manage-rooms.html and
manage-sections.html. Field names match the name="..." of the form inputs.

PUT only changes the fields that are sent; the other fields keep their values.
"""
from flask import request
from werkzeug.security import generate_password_hash

from seed_data import DEPT_SUBJECTS, LAB_TYPES

from . import api_bp
from .common import (DESIGNATIONS, ApiError, department, id_list, must_exist, ok, open_db,
                     read_body, text, whole_number)

ROOM_TYPES = ["Classroom", "Lab"]
LAB_USES = [key for key in LAB_TYPES if key not in ("NONE", "CLASSROOM")]


def check_ids_exist(conn, table, ids, label):
    for row_id in ids:
        must_exist(conn, table, row_id, label)


def search_term():
    return "%" + request.args.get("search", "").strip() + "%"


# =================================================================== faculty
FACULTY_SQL = """
    SELECT f.*,
           COALESCE((SELECT SUM(s.theory_periods + s.lab_periods)
                     FROM allocations a JOIN subjects s ON s.id = a.subject_id
                     WHERE a.faculty_id = f.id), 0) AS allocated_periods,
           (SELECT COUNT(*) FROM timetable t WHERE t.faculty_id = f.id) AS scheduled_periods
    FROM faculty f
"""


def faculty_json(conn, row):
    subjects = conn.execute("""SELECT s.id, s.code FROM faculty_subjects fs
                               JOIN subjects s ON s.id = fs.subject_id
                               WHERE fs.faculty_id = ? ORDER BY s.code""", (row["id"],)).fetchall()
    has_login = conn.execute("SELECT 1 FROM users WHERE faculty_id = ?", (row["id"],)).fetchone() is not None
    return {
        "hasLogin": has_login,
        "id": row["id"],
        "code": row["faculty_code"],
        "name": row["name"],
        "email": row["email"],
        "department": row["department"],
        "designation": row["designation"],
        "maxHours": row["max_periods"],
        "subjectIds": [s["id"] for s in subjects],
        "subjects": [s["code"] for s in subjects],
        "allocatedHours": row["allocated_periods"],
        "scheduledHours": row["scheduled_periods"],
    }


def get_faculty(conn, faculty_id):
    row = conn.execute(FACULTY_SQL + " WHERE f.id = ?", (faculty_id,)).fetchone()
    if row is None:
        raise ApiError(f"Faculty {faculty_id} was not found.", 404)
    return faculty_json(conn, row)


def read_faculty(conn, data, faculty_id=None):
    form = {
        "name": text(data.get("name"), "Faculty name"),
        "email": text(data.get("email"), "Email", required=False).lower(),
        "department": department(data.get("department")),
        "designation": text(data.get("designation"), "Designation", required=False, max_length=60),
        "maxHours": whole_number(data.get("maxHours", 16), "Max hours per week", 1, 35),
        "subjectIds": id_list(data.get("subjectIds"), "subjectIds"),
    }
    if form["email"]:
        if "@" not in form["email"]:
            raise ApiError("Enter a valid email address.")
        same = conn.execute("SELECT id FROM faculty WHERE lower(email) = ? AND id != ?",
                            (form["email"], faculty_id or 0)).fetchone()
        if same:
            raise ApiError(f"Another faculty already uses the email {form['email']}.", 409)
    check_ids_exist(conn, "subjects", form["subjectIds"], "Subject")

    # Optional: a password creates (or changes) this faculty's login.
    # The login name is the email address.
    form["password"] = str(data.get("password") or "")
    if form["password"]:
        if len(form["password"]) < 6:
            raise ApiError("The login password must have at least 6 characters.")
        if not form["email"]:
            raise ApiError("Enter an email address. It is the faculty's login name.")
        taken = conn.execute("SELECT id FROM users WHERE username = ? AND (faculty_id IS NULL OR faculty_id != ?)",
                             (form["email"], faculty_id or 0)).fetchone()
        if taken:
            raise ApiError(f"The login name {form['email']} is already used.", 409)
    return form


def save_faculty_login(conn, faculty_id, form):
    if not form["password"]:
        return
    password_hash = generate_password_hash(form["password"])
    if conn.execute("SELECT 1 FROM users WHERE faculty_id = ?", (faculty_id,)).fetchone():
        conn.execute("UPDATE users SET username = ?, password_hash = ? WHERE faculty_id = ?",
                     (form["email"], password_hash, faculty_id))
    else:
        conn.execute("INSERT INTO users (username, password_hash, role, faculty_id) VALUES (?, ?, 'faculty', ?)",
                     (form["email"], password_hash, faculty_id))


def save_faculty_subjects(conn, faculty_id, subject_ids):
    conn.execute("DELETE FROM faculty_subjects WHERE faculty_id = ?", (faculty_id,))
    conn.executemany("INSERT INTO faculty_subjects (faculty_id, subject_id) VALUES (?, ?)",
                     [(faculty_id, sid) for sid in subject_ids])


def faculty_warnings(form):
    if form["designation"] and form["designation"] not in DESIGNATIONS:
        return [f"Designation '{form['designation']}' is not one of: " + ", ".join(DESIGNATIONS) + "."]
    if not form["subjectIds"]:
        return ["No subjects selected. This faculty will not be allocated any classes."]
    return []


@api_bp.route("/faculty")
def faculty_list():
    with open_db() as conn:
        rows = conn.execute(FACULTY_SQL + """
            WHERE f.name LIKE ? OR f.email LIKE ? OR f.faculty_code LIKE ? OR f.department LIKE ?
            ORDER BY f.name""", (search_term(),) * 4).fetchall()
        return ok([faculty_json(conn, r) for r in rows])


@api_bp.route("/faculty/<int:faculty_id>")
def faculty_get(faculty_id):
    with open_db() as conn:
        return ok(get_faculty(conn, faculty_id))


@api_bp.route("/faculty", methods=["POST"])
def faculty_create():
    with open_db() as conn:
        form = read_faculty(conn, read_body())
        cur = conn.execute("""INSERT INTO faculty (name, department, max_periods, email, designation)
                              VALUES (?, ?, ?, ?, ?)""",
                           (form["name"], form["department"], form["maxHours"], form["email"],
                            form["designation"]))
        faculty_id = cur.lastrowid
        conn.execute("UPDATE faculty SET faculty_code = ? WHERE id = ?", (f"F{faculty_id:03d}", faculty_id))
        save_faculty_subjects(conn, faculty_id, form["subjectIds"])
        save_faculty_login(conn, faculty_id, form)
        conn.commit()
        return ok(get_faculty(conn, faculty_id), 201, warnings=faculty_warnings(form))


@api_bp.route("/faculty/<int:faculty_id>", methods=["PUT"])
def faculty_update(faculty_id):
    with open_db() as conn:
        current = get_faculty(conn, faculty_id)
        form = read_faculty(conn, {**current, **read_body()}, faculty_id)
        conn.execute("""UPDATE faculty SET name = ?, department = ?, max_periods = ?, email = ?,
                        designation = ? WHERE id = ?""",
                     (form["name"], form["department"], form["maxHours"], form["email"],
                      form["designation"], faculty_id))
        save_faculty_subjects(conn, faculty_id, form["subjectIds"])
        # keep the faculty login name in step with the email
        if form["email"] and form["email"] != current["email"]:
            conn.execute("UPDATE users SET username = ? WHERE faculty_id = ?", (form["email"], faculty_id))
        save_faculty_login(conn, faculty_id, form)
        conn.commit()
        warnings = faculty_warnings(form) + ["Run 'Generate timetable' again to use the changes."]
        return ok(get_faculty(conn, faculty_id), warnings=warnings)


@api_bp.route("/faculty/<int:faculty_id>", methods=["DELETE"])
def faculty_delete(faculty_id):
    with open_db() as conn:
        must_exist(conn, "faculty", faculty_id, "Faculty")
        removed = conn.execute("DELETE FROM timetable WHERE faculty_id = ?", (faculty_id,)).rowcount
        conn.execute("DELETE FROM faculty WHERE id = ?", (faculty_id,))   # allocations, leave, login go too
        conn.commit()
    return ok({"id": faculty_id, "removedTimetablePeriods": removed})


# ================================================================== subjects
SUBJECT_SQL = """
    SELECT s.*,
           (SELECT COUNT(*) FROM section_subjects ss WHERE ss.subject_id = s.id) AS n_sections,
           (SELECT COUNT(*) FROM faculty_subjects fs WHERE fs.subject_id = s.id) AS n_faculty
    FROM subjects s
"""


def subject_type(theory, lab):
    if theory and lab:
        return "Theory + Lab"
    return "Lab" if lab else "Theory"


def subject_json(row):
    return {
        "id": row["id"],
        "code": row["code"],
        "name": row["name"],
        "department": row["department"],
        "type": subject_type(row["theory_periods"], row["lab_periods"]),
        "hoursPerWeek": row["theory_periods"] + row["lab_periods"],
        "theoryPeriods": row["theory_periods"],
        "labPeriods": row["lab_periods"],
        "labType": row["lab_type"],
        "sectionCount": row["n_sections"],
        "facultyCount": row["n_faculty"],
    }


def get_subject(conn, subject_id):
    row = conn.execute(SUBJECT_SQL + " WHERE s.id = ?", (subject_id,)).fetchone()
    if row is None:
        raise ApiError(f"Subject {subject_id} was not found.", 404)
    return subject_json(row)


def read_subject(conn, data, subject_id=None):
    """The frontend sends type + hoursPerWeek. A subject with both theory and lab
    periods can be sent as theoryPeriods + labPeriods (+ labType) instead."""
    form = {
        "code": text(data.get("code"), "Subject code", max_length=20).upper(),
        "name": text(data.get("name"), "Subject name"),
        "department": department(data.get("department")),
    }

    if "theoryPeriods" in data or "labPeriods" in data:
        theory = whole_number(data.get("theoryPeriods", 0), "Theory periods", 0, 10)
        lab = whole_number(data.get("labPeriods", 0), "Lab periods", 0, 10)
    else:
        kind = str(data.get("type", "Theory")).strip()
        hours = whole_number(data.get("hoursPerWeek"), "Hours per week", 1, 10)
        if kind == "Theory":
            theory, lab = hours, 0
        elif kind == "Lab":
            theory, lab = 0, hours
        else:
            raise ApiError("Type must be Theory or Lab. For both, send theoryPeriods and labPeriods.")
    if theory + lab == 0:
        raise ApiError("A subject needs at least one theory or lab period.")

    lab_type = str(data.get("labType") or "NONE").strip().upper()
    if lab == 0:
        lab_type = "NONE"
    elif lab_type == "NONE":
        lab_type = "CLASSROOM"          # no lab chosen: hold it in the section's own classroom
    if lab_type not in LAB_TYPES:
        raise ApiError("Lab type must be one of: " + ", ".join(LAB_TYPES) + ".")

    same = conn.execute("SELECT id FROM subjects WHERE code = ? AND id != ?",
                        (form["code"], subject_id or 0)).fetchone()
    if same:
        raise ApiError(f"Subject code {form['code']} already exists.", 409)

    form.update(theory=theory, lab=lab, lab_type=lab_type)
    return form


@api_bp.route("/subjects")
def subject_list():
    with open_db() as conn:
        rows = conn.execute(SUBJECT_SQL + """
            WHERE s.code LIKE ? OR s.name LIKE ? OR s.department LIKE ?
            ORDER BY s.department, s.code""", (search_term(),) * 3).fetchall()
    return ok([subject_json(r) for r in rows])


@api_bp.route("/subjects/<int:subject_id>")
def subject_get(subject_id):
    with open_db() as conn:
        return ok(get_subject(conn, subject_id))


@api_bp.route("/subjects", methods=["POST"])
def subject_create():
    with open_db() as conn:
        form = read_subject(conn, read_body())
        cur = conn.execute("""INSERT INTO subjects (code, name, department, theory_periods, lab_periods,
                              lab_type) VALUES (?, ?, ?, ?, ?, ?)""",
                           (form["code"], form["name"], form["department"], form["theory"],
                            form["lab"], form["lab_type"]))
        conn.commit()
        return ok(get_subject(conn, cur.lastrowid), 201)


@api_bp.route("/subjects/<int:subject_id>", methods=["PUT"])
def subject_update(subject_id):
    with open_db() as conn:
        current = get_subject(conn, subject_id)
        data = read_body()
        # If the page sends type + hoursPerWeek, those replace the old period split.
        if ("type" in data or "hoursPerWeek" in data) and \
                not ("theoryPeriods" in data or "labPeriods" in data):
            current.pop("theoryPeriods")
            current.pop("labPeriods")
        form = read_subject(conn, {**current, **data}, subject_id)
        conn.execute("""UPDATE subjects SET code = ?, name = ?, department = ?, theory_periods = ?,
                        lab_periods = ?, lab_type = ? WHERE id = ?""",
                     (form["code"], form["name"], form["department"], form["theory"], form["lab"],
                      form["lab_type"], subject_id))
        conn.commit()
        return ok(get_subject(conn, subject_id),
                  warnings=["Run 'Generate timetable' again to use the changes."])


@api_bp.route("/subjects/<int:subject_id>", methods=["DELETE"])
def subject_delete(subject_id):
    with open_db() as conn:
        must_exist(conn, "subjects", subject_id, "Subject")
        used = conn.execute("""SELECT GROUP_CONCAT(sec.name, ', ') FROM section_subjects ss
                               JOIN sections sec ON sec.id = ss.section_id
                               WHERE ss.subject_id = ?""", (subject_id,)).fetchone()[0]
        if used:
            raise ApiError(f"This subject is studied by {used}. Remove it from those sections first.", 409)
        conn.execute("DELETE FROM timetable WHERE subject_id = ?", (subject_id,))
        conn.execute("DELETE FROM subjects WHERE id = ?", (subject_id,))
        conn.commit()
    return ok({"id": subject_id})


# ===================================================================== rooms
def room_json(row):
    return {
        "id": row["id"],
        "name": row["name"],
        "type": row["room_type"],
        "capacity": row["capacity"],
        "building": row["building"],
        "labUses": [u for u in row["lab_uses"].split(",") if u],
    }


def get_room(conn, room_id):
    return room_json(must_exist(conn, "rooms", room_id, "Room"))


def read_room(conn, data, room_id=None):
    form = {
        "name": text(data.get("name"), "Room name", max_length=50),
        "type": str(data.get("type", "Classroom")).strip(),
        "capacity": whole_number(data.get("capacity", 60), "Capacity", 1, 500),
        "building": text(data.get("building"), "Building", required=False, max_length=50),
    }
    if form["type"] not in ROOM_TYPES:
        raise ApiError("Room type must be Classroom or Lab.")

    uses = data.get("labUses") or []
    if isinstance(uses, str):
        uses = uses.split(",")
    uses = [str(u).strip().upper() for u in uses if str(u).strip()]
    for use in uses:
        if use not in LAB_USES:
            raise ApiError("labUses must be from: " + ", ".join(LAB_USES) + ".")
    form["labUses"] = ",".join(uses) if form["type"] == "Lab" else ""

    same = conn.execute("SELECT id FROM rooms WHERE lower(name) = lower(?) AND id != ?",
                        (form["name"], room_id or 0)).fetchone()
    if same:
        raise ApiError(f"Room {form['name']} already exists.", 409)
    return form


def room_warnings(form):
    if form["type"] == "Lab" and not form["labUses"]:
        return ["This lab has no labUses (e.g. COMPUTER), so the timetable generator will not use it."]
    return []


@api_bp.route("/rooms")
def room_list():
    with open_db() as conn:
        rows = conn.execute("""SELECT * FROM rooms WHERE name LIKE ? OR building LIKE ? OR room_type LIKE ?
                               ORDER BY room_type, name""", (search_term(),) * 3).fetchall()
    return ok([room_json(r) for r in rows])


@api_bp.route("/rooms/<int:room_id>")
def room_get(room_id):
    with open_db() as conn:
        return ok(get_room(conn, room_id))


@api_bp.route("/rooms", methods=["POST"])
def room_create():
    with open_db() as conn:
        form = read_room(conn, read_body())
        cur = conn.execute("""INSERT INTO rooms (name, room_type, lab_uses, capacity, building)
                              VALUES (?, ?, ?, ?, ?)""",
                           (form["name"], form["type"], form["labUses"], form["capacity"], form["building"]))
        conn.commit()
        return ok(get_room(conn, cur.lastrowid), 201, warnings=room_warnings(form))


@api_bp.route("/rooms/<int:room_id>", methods=["PUT"])
def room_update(room_id):
    with open_db() as conn:
        current = get_room(conn, room_id)
        form = read_room(conn, {**current, **read_body()}, room_id)
        if form["type"] == "Lab" and current["type"] == "Classroom":
            home = conn.execute("SELECT name FROM sections WHERE home_room_id = ?", (room_id,)).fetchone()
            if home:
                raise ApiError(f"This room is the classroom of {home['name']}, so it can't become a lab.", 409)
        conn.execute("""UPDATE rooms SET name = ?, room_type = ?, lab_uses = ?, capacity = ?, building = ?
                        WHERE id = ?""",
                     (form["name"], form["type"], form["labUses"], form["capacity"], form["building"], room_id))
        conn.commit()
        return ok(get_room(conn, room_id), warnings=room_warnings(form))


@api_bp.route("/rooms/<int:room_id>", methods=["DELETE"])
def room_delete(room_id):
    with open_db() as conn:
        must_exist(conn, "rooms", room_id, "Room")
        home = conn.execute("SELECT name FROM sections WHERE home_room_id = ?", (room_id,)).fetchone()
        if home:
            raise ApiError(f"This room is the classroom of {home['name']}. Give that section another room first.", 409)
        used = conn.execute("SELECT COUNT(*) FROM timetable WHERE room_id = ?", (room_id,)).fetchone()[0]
        if used:
            raise ApiError(f"This room is used by {used} timetable periods. "
                           "Remove those classes or generate the timetable again first.", 409)
        conn.execute("DELETE FROM rooms WHERE id = ?", (room_id,))
        conn.commit()
    return ok({"id": room_id})


# ================================================================== sections
SECTION_SQL = """
    SELECT sec.*, r.name AS home_room,
           COALESCE((SELECT SUM(s.theory_periods) FROM section_subjects ss
                     JOIN subjects s ON s.id = ss.subject_id WHERE ss.section_id = sec.id), 0) AS theory,
           COALESCE((SELECT SUM(s.lab_periods) FROM section_subjects ss
                     JOIN subjects s ON s.id = ss.subject_id WHERE ss.section_id = sec.id), 0) AS lab
    FROM sections sec LEFT JOIN rooms r ON r.id = sec.home_room_id
"""


def section_json(conn, row):
    subjects = conn.execute("""SELECT s.id, s.code FROM section_subjects ss
                               JOIN subjects s ON s.id = ss.subject_id
                               WHERE ss.section_id = ? ORDER BY s.code""", (row["id"],)).fetchall()
    return {
        "id": row["id"],
        "name": row["name"],
        "department": row["department"],
        "year": row["year"],
        "strength": row["strength"],
        "homeRoomId": row["home_room_id"],
        "homeRoom": row["home_room"],
        "subjectIds": [s["id"] for s in subjects],
        "subjects": [s["code"] for s in subjects],
        "theoryPeriods": row["theory"],
        "labPeriods": row["lab"],
    }


def get_section(conn, section_id):
    row = conn.execute(SECTION_SQL + " WHERE sec.id = ?", (section_id,)).fetchone()
    if row is None:
        raise ApiError(f"Section {section_id} was not found.", 404)
    return section_json(conn, row)


def free_classroom(conn, section_id):
    """A classroom that is not yet the home room of another section."""
    row = conn.execute("""SELECT id FROM rooms WHERE room_type = 'Classroom' AND id NOT IN
                          (SELECT home_room_id FROM sections WHERE home_room_id IS NOT NULL AND id != ?)
                          ORDER BY name LIMIT 1""", (section_id or 0,)).fetchone()
    if row is None:
        raise ApiError("Every classroom already belongs to a section. Add a room or send homeRoomId.", 409)
    return row["id"]


def read_section(conn, data, section_id=None):
    form = {
        "name": text(data.get("name"), "Section name", max_length=30),
        "department": department(data.get("department")),
        "year": whole_number(data.get("year", 1), "Year", 1, 4),
        "strength": whole_number(data.get("strength", 60), "Strength", 1, 300),
    }
    same = conn.execute("SELECT id FROM sections WHERE lower(name) = lower(?) AND id != ?",
                        (form["name"], section_id or 0)).fetchone()
    if same:
        raise ApiError(f"Section {form['name']} already exists.", 409)

    room_id = data.get("homeRoomId")
    if room_id in (None, ""):
        form["homeRoomId"] = free_classroom(conn, section_id)
    else:
        room = must_exist(conn, "rooms", whole_number(room_id, "homeRoomId", 1, 10**9), "Room")
        if room["room_type"] != "Classroom":
            raise ApiError("The home room of a section must be a Classroom.")
        form["homeRoomId"] = room["id"]

    if "subjectIds" in data:
        form["subjectIds"] = id_list(data.get("subjectIds"), "subjectIds")
    else:
        # new section without a subject list: use the department's usual subjects
        codes = DEPT_SUBJECTS.get(form["department"], [])
        form["subjectIds"] = [r["id"] for r in conn.execute(
            f"SELECT id FROM subjects WHERE code IN ({','.join('?' * len(codes))})", codes)] if codes else []
    check_ids_exist(conn, "subjects", form["subjectIds"], "Subject")
    return form


def save_section_subjects(conn, section_id, subject_ids):
    conn.execute("DELETE FROM section_subjects WHERE section_id = ?", (section_id,))
    conn.executemany("INSERT INTO section_subjects (section_id, subject_id) VALUES (?, ?)",
                     [(section_id, sid) for sid in subject_ids])


@api_bp.route("/sections")
def section_list():
    with open_db() as conn:
        rows = conn.execute(SECTION_SQL + " WHERE sec.name LIKE ? OR sec.department LIKE ? ORDER BY sec.id",
                            (search_term(),) * 2).fetchall()
        return ok([section_json(conn, r) for r in rows])


@api_bp.route("/sections/<int:section_id>")
def section_get(section_id):
    with open_db() as conn:
        return ok(get_section(conn, section_id))


@api_bp.route("/sections", methods=["POST"])
def section_create():
    with open_db() as conn:
        form = read_section(conn, read_body())
        cur = conn.execute("""INSERT INTO sections (name, department, year, strength, home_room_id)
                              VALUES (?, ?, ?, ?, ?)""",
                           (form["name"], form["department"], form["year"], form["strength"], form["homeRoomId"]))
        save_section_subjects(conn, cur.lastrowid, form["subjectIds"])
        conn.commit()
        return ok(get_section(conn, cur.lastrowid), 201)


@api_bp.route("/sections/<int:section_id>", methods=["PUT"])
def section_update(section_id):
    with open_db() as conn:
        current = get_section(conn, section_id)
        form = read_section(conn, {**current, **read_body()}, section_id)
        conn.execute("""UPDATE sections SET name = ?, department = ?, year = ?, strength = ?, home_room_id = ?
                        WHERE id = ?""",
                     (form["name"], form["department"], form["year"], form["strength"], form["homeRoomId"],
                      section_id))
        save_section_subjects(conn, section_id, form["subjectIds"])
        conn.commit()
        return ok(get_section(conn, section_id),
                  warnings=["Run 'Generate timetable' again to use the changes."])


@api_bp.route("/sections/<int:section_id>", methods=["DELETE"])
def section_delete(section_id):
    with open_db() as conn:
        must_exist(conn, "sections", section_id, "Section")
        removed = conn.execute("DELETE FROM timetable WHERE section_id = ?", (section_id,)).rowcount
        conn.execute("DELETE FROM sections WHERE id = ?", (section_id,))  # its subjects and allocations go too
        conn.commit()
    return ok({"id": section_id, "removedTimetablePeriods": removed})
