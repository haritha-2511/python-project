"""Timetable Builder (timetable.html) and the timetable parts of other pages.

The saved "timetable" table is the one true timetable:
  * POST /api/timetable/generate  fills it automatically (allocation + generator)
  * POST / PUT / DELETE           change single periods by hand (with clash check)
  * GET                           reads it
"""
from flask import request

from allocation import run_allocation
from timetable.data_loader import get_data
from timetable.generator import generate
from timetable.saver import save_timetable
from timetable.slots import DAY_PERIODS, PERIODS

from . import api_bp
from .common import (ApiError, day_name, day_order, find_id, must_exist, ok, open_db, read_body, timing,
                     whole_number)
from .settings_api import settings_json

SLOT_SQL = """
    SELECT t.id, t.day, t.slot, t.slot_type,
           t.section_id, sec.name AS section,
           t.subject_id, s.code AS subject_code, s.name AS subject_name,
           t.faculty_id, f.name AS faculty,
           t.room_id, r.name AS room, r.room_type
    FROM timetable t
    LEFT JOIN sections sec ON sec.id = t.section_id
    LEFT JOIN subjects s   ON s.id = t.subject_id
    LEFT JOIN faculty f    ON f.id = t.faculty_id
    LEFT JOIN rooms r      ON r.id = t.room_id
"""


def slot_json(row, clash_ids=()):
    is_library = row["subject_id"] is None
    return {
        "id": row["id"],
        "day": row["day"],
        "period": row["slot"],
        "timing": timing(row["slot"]),
        "slotType": "Library" if is_library else row["slot_type"],
        "sectionId": row["section_id"],
        "section": row["section"],
        "subjectId": row["subject_id"],
        "subjectCode": "LIB" if is_library else row["subject_code"],
        "subjectName": "Library" if is_library else row["subject_name"],
        "facultyId": row["faculty_id"],
        "faculty": row["faculty"] or "",
        "roomId": row["room_id"],
        "room": row["room"] or "",
        "clash": row["id"] in clash_ids,
    }


def sorted_rows(rows):
    return sorted(rows, key=lambda r: (day_order(r["day"]), r["slot"], r["section"] or ""))


def read_slots(conn, where="", params=()):
    """All saved periods matching the WHERE text, as JSON, with clash flags."""
    from .clashes_api import clash_slot_ids
    rows = conn.execute(SLOT_SQL + (" WHERE " + where if where else ""), params).fetchall()
    clash_ids = clash_slot_ids(conn)
    return [slot_json(r, clash_ids) for r in sorted_rows(rows)]


def timetable_filter(conn, args):
    """?section= / ?faculty= / ?room= (id or name) -> (kind, id, name, where, params)."""
    for kind, table, column in (("section", "sections", "section_id"),
                                ("faculty", "faculty", "faculty_id"),
                                ("room", "rooms", "room_id")):
        value = args.get(kind, "").strip()
        if value:
            row_id = find_id(conn, table, value, kind.capitalize())
            name = conn.execute(f"SELECT name FROM {table} WHERE id = ?", (row_id,)).fetchone()["name"]
            return kind, row_id, name, f"t.{column} = ?", (row_id,)
    return "all", None, "All", "", ()


def subject_hours(conn, section_id):
    """Assigned / required periods for every subject of one section."""
    rows = conn.execute("""
        SELECT s.id, s.code, s.name, s.theory_periods + s.lab_periods AS required,
               (SELECT COUNT(*) FROM timetable t
                WHERE t.section_id = ss.section_id AND t.subject_id = s.id) AS assigned
        FROM section_subjects ss JOIN subjects s ON s.id = ss.subject_id
        WHERE ss.section_id = ? ORDER BY s.code""", (section_id,)).fetchall()
    return [{"subjectId": r["id"], "subjectCode": r["code"], "subjectName": r["name"],
             "assigned": r["assigned"], "required": r["required"]} for r in rows]


@api_bp.route("/timetable")
def timetable_get():
    """?section= / ?faculty= / ?room= picks the timetable.
    ?week=YYYY-MM-DD shows that real week: dates, leave and cover are added."""
    from .week import apply_week, read_week
    with open_db() as conn:
        kind, row_id, name, where, params = timetable_filter(conn, request.args)
        week = read_week(request.args)
        slots = read_slots(conn, where, params)
        if week:
            apply_week(conn, slots, week, kind, row_id)
        answer = {
            "view": kind, "id": row_id, "name": name,
            **settings_json(),
            "week": week,
            "slots": slots,
        }
        if kind == "section":
            answer["subjectHours"] = subject_hours(conn, row_id)
    return ok(answer)


# ------------------------------------------------------------ manual editing
def check_clash(conn, day, period, section_id, faculty_id, room_id, slot_id):
    """Raise a 409 error if the section, faculty or room is already busy."""
    def busy(column, value):
        return conn.execute(SLOT_SQL + f" WHERE t.day = ? AND t.slot = ? AND t.{column} = ? AND t.id != ?",
                            (day, period, value, slot_id or 0)).fetchone()

    when = f"on {day} P{period}"
    row = busy("faculty_id", faculty_id)
    if row:
        raise ApiError(f"Faculty clash: {row['faculty']} already teaches {row['section']} {when}.", 409)
    row = busy("room_id", room_id)
    if row:
        raise ApiError(f"Room clash: {row['room']} is already used by {row['section']} {when}.", 409)
    row = busy("section_id", section_id)
    if row:
        what = row["subject_code"] or "Library"
        raise ApiError(f"Section clash: {row['section']} already has {what} {when}.", 409)


def save_slot(conn, data, slot_id=None):
    section = must_exist(conn, "sections", whole_number(data.get("sectionId"), "sectionId", 1, 10**9), "Section")
    subject = must_exist(conn, "subjects", whole_number(data.get("subjectId"), "subjectId", 1, 10**9), "Subject")
    faculty = must_exist(conn, "faculty", whole_number(data.get("facultyId"), "facultyId", 1, 10**9), "Faculty")
    room = must_exist(conn, "rooms", whole_number(data.get("roomId"), "roomId", 1, 10**9), "Room")
    day = day_name(data.get("day"))
    period = whole_number(data.get("period"), "Period", 1, max(PERIODS))
    if period not in DAY_PERIODS[day]:
        raise ApiError(f"{day} has no period {period}.")

    slot_type = str(data.get("slotType") or "").strip() or ("Lab" if room["room_type"] == "Lab" else "Theory")
    if slot_type not in ("Theory", "Lab"):
        raise ApiError("slotType must be Theory or Lab.")

    check_clash(conn, day, period, section["id"], faculty["id"], room["id"], slot_id)

    values = (day, period, subject["id"], faculty["id"], room["id"], section["id"], slot_type)
    if slot_id:
        conn.execute("""UPDATE timetable SET day = ?, slot = ?, subject_id = ?, faculty_id = ?, room_id = ?,
                        section_id = ?, slot_type = ? WHERE id = ?""", values + (slot_id,))
    else:
        slot_id = conn.execute("""INSERT INTO timetable (day, slot, subject_id, faculty_id, room_id,
                                  section_id, slot_type) VALUES (?, ?, ?, ?, ?, ?, ?)""", values).lastrowid
    conn.commit()

    # Things that are allowed but worth telling the admin about
    warnings = []
    if not conn.execute("SELECT 1 FROM section_subjects WHERE section_id = ? AND subject_id = ?",
                        (section["id"], subject["id"])).fetchone():
        warnings.append(f"{subject['code']} is not in the subject list of {section['name']}.")
    if not conn.execute("SELECT 1 FROM faculty_subjects WHERE faculty_id = ? AND subject_id = ?",
                        (faculty["id"], subject["id"])).fetchone():
        warnings.append(f"{faculty['name']} is not marked as able to teach {subject['code']}.")
    total = conn.execute("SELECT COUNT(*) FROM timetable WHERE faculty_id = ?", (faculty["id"],)).fetchone()[0]
    if total > faculty["max_periods"]:
        warnings.append(f"{faculty['name']} now has {total} periods, more than the maximum of "
                        f"{faculty['max_periods']}.")
    if room["capacity"] < section["strength"]:
        warnings.append(f"Room {room['name']} holds {room['capacity']} but {section['name']} has "
                        f"{section['strength']} students.")

    row = conn.execute(SLOT_SQL + " WHERE t.id = ?", (slot_id,)).fetchone()
    return slot_json(row), warnings


@api_bp.route("/timetable", methods=["POST"])
def timetable_create():
    """Body: {sectionId, day, period, subjectId, facultyId, roomId, slotType?}.
    If the body has an "id", that period is edited instead (same as PUT)."""
    data = read_body()
    with open_db() as conn:
        if data.get("id"):
            slot_id = whole_number(data["id"], "id", 1, 10**9)
            must_exist(conn, "timetable", slot_id, "Timetable period")
            slot, warnings = save_slot(conn, data, slot_id)
            return ok(slot, warnings=warnings)
        slot, warnings = save_slot(conn, data)
    return ok(slot, 201, warnings=warnings)


@api_bp.route("/timetable/<int:slot_id>", methods=["PUT"])
def timetable_update(slot_id):
    with open_db() as conn:
        row = conn.execute(SLOT_SQL + " WHERE t.id = ?", (slot_id,)).fetchone()
        if row is None:
            raise ApiError(f"Timetable period {slot_id} was not found.", 404)
        current = slot_json(row)
        slot, warnings = save_slot(conn, {**current, **read_body()}, slot_id)
    return ok(slot, warnings=warnings)


@api_bp.route("/timetable/<int:slot_id>", methods=["DELETE"])
def timetable_delete(slot_id):
    with open_db() as conn:
        must_exist(conn, "timetable", slot_id, "Timetable period")
        conn.execute("DELETE FROM timetable WHERE id = ?", (slot_id,))
        conn.commit()
    return ok({"id": slot_id})


# --------------------------------------------------------- automatic version
@api_bp.route("/timetable/generate", methods=["POST"])
def timetable_generate():
    """Allocate faculty to every section-subject, build the whole timetable and save it.
    This REPLACES the saved timetable, including manual changes."""
    with open_db() as conn:
        allocation = run_allocation(conn)
        conn.commit()

    data = get_data()
    if not data:
        raise ApiError("Nothing to schedule: no faculty could be allocated. "
                       "Add faculty and the subjects they can teach first.", 409)
    schedule, problems = generate(data)
    saved = save_timetable(schedule)
    return ok({
        "allocated": allocation["assigned"],
        "unallocated": allocation["unallocated"],
        "savedPeriods": saved,
        "problems": problems,
    })


@api_bp.route("/allocation")
def allocation_get():
    """Which faculty teaches which subject to which section (made by generate)."""
    with open_db() as conn:
        rows = conn.execute("""
            SELECT sec.id AS section_id, sec.name AS section, s.id AS subject_id, s.code, s.name,
                   s.theory_periods + s.lab_periods AS periods, f.id AS faculty_id, f.name AS faculty
            FROM sections sec
            JOIN section_subjects ss ON ss.section_id = sec.id
            JOIN subjects s ON s.id = ss.subject_id
            LEFT JOIN allocations a ON a.section_id = sec.id AND a.subject_id = s.id
            LEFT JOIN faculty f ON f.id = a.faculty_id
            ORDER BY sec.id, s.code""").fetchall()
    return ok([{"sectionId": r["section_id"], "section": r["section"], "subjectId": r["subject_id"],
                "subjectCode": r["code"], "subjectName": r["name"], "periods": r["periods"],
                "facultyId": r["faculty_id"], "faculty": r["faculty"]} for r in rows])
