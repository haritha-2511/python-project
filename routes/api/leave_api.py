"""Staff Leave & Substitutes (leave.html) and Apply Leave on faculty-dashboard.html.

Leave is for one date. The classes to cover are the ones the faculty teaches
on that weekday. Cover is saved in the substitutions table by date + period +
section, so it stays right when the timetable is generated again.

A substitute must be free in that period, not on leave that day and not
already covering another class at that time. Cover does not count towards
the weekly workload, so people at their weekly maximum can still cover.
"""
from datetime import timedelta

from flask import request

from . import api_bp
from .common import (ApiError, check_can_see_faculty, is_admin, must_exist, ok, open_db, own_faculty_id,
                     parse_date, read_body, text, timing, weekday_of, whole_number)
from .timetable_api import SLOT_SQL

LEAVE_SQL = """SELECT l.*, f.name AS faculty FROM leaves l JOIN faculty f ON f.id = l.faculty_id"""


def classes_on(conn, faculty_id, a_date):
    """The faculty's classes on the weekday of that date."""
    return conn.execute(SLOT_SQL + " WHERE t.faculty_id = ? AND t.day = ? ORDER BY t.slot",
                        (faculty_id, weekday_of(a_date))).fetchall()


def saved_cover(conn, leave_id):
    """{(period, section_id): substitution row with substitute name} for one leave."""
    rows = conn.execute("""SELECT s.*, f.name AS substitute FROM substitutions s
                           JOIN faculty f ON f.id = s.substitute_id WHERE s.leave_id = ?""", (leave_id,)).fetchall()
    return {(r["slot"], r["section_id"]): r for r in rows}


def leave_json(conn, row):
    a_date = parse_date(row["date"])
    classes = classes_on(conn, row["faculty_id"], a_date)
    cover = saved_cover(conn, row["id"])
    substitutes = []
    for c in classes:
        sub = cover.get((c["slot"], c["section_id"]))
        if sub:
            substitutes.append({"period": c["slot"], "section": c["section"], "sectionId": c["section_id"],
                                "subjectCode": c["subject_code"], "substituteId": sub["substitute_id"],
                                "substitute": sub["substitute"]})
    return {
        "id": row["id"],
        "facultyId": row["faculty_id"],
        "faculty": row["faculty"],
        "date": row["date"],
        "day": weekday_of(a_date),
        "reason": row["reason"],
        "classes": len(classes),
        "covered": len(substitutes),
        "uncovered": len(classes) - len(substitutes),
        "substitutes": substitutes,
        "createdAt": row["created_at"],
    }


def substitute_plan(conn, faculty_id, a_date, leave_id=None):
    """For each class the faculty misses on that date: who could cover it.
    With leave_id, the cover already saved for that leave is shown as substituteId."""
    day = weekday_of(a_date)
    date_text = a_date.isoformat()
    classes = classes_on(conn, faculty_id, a_date)
    if not classes:
        return day, []

    busy = {(r["faculty_id"], r["slot"]) for r in
            conn.execute("SELECT faculty_id, slot FROM timetable WHERE day = ? AND faculty_id IS NOT NULL", (day,))}
    on_leave = {faculty_id} | {r["faculty_id"] for r in
                               conn.execute("SELECT faculty_id FROM leaves WHERE date = ?", (date_text,))}
    covering = {(r["substitute_id"], r["slot"]) for r in conn.execute(
        "SELECT substitute_id, slot FROM substitutions WHERE date = ? AND leave_id != ?", (date_text, leave_id or 0))}

    monday = a_date - timedelta(days=a_date.weekday())
    cover_this_week = {r["substitute_id"]: r["n"] for r in conn.execute(
        """SELECT substitute_id, COUNT(*) AS n FROM substitutions WHERE date BETWEEN ? AND ?
           GROUP BY substitute_id""", (monday.isoformat(), (monday + timedelta(days=6)).isoformat()))}

    faculty = conn.execute("""SELECT f.id, f.name, f.department, f.max_periods,
                                     (SELECT COUNT(*) FROM timetable t WHERE t.faculty_id = f.id) AS load
                              FROM faculty f""").fetchall()
    can_teach = {(r["faculty_id"], r["subject_id"]) for r in
                 conn.execute("SELECT faculty_id, subject_id FROM faculty_subjects")}
    assigned = saved_cover(conn, leave_id) if leave_id else {}

    plan = []
    for c in classes:
        candidates = []
        for f in faculty:
            if f["id"] in on_leave or (f["id"], c["slot"]) in busy or (f["id"], c["slot"]) in covering:
                continue
            candidates.append({"id": f["id"], "name": f["name"], "department": f["department"],
                               "load": f["load"], "max": f["max_periods"],
                               "coverThisWeek": cover_this_week.get(f["id"], 0),
                               "canTeach": (f["id"], c["subject_id"]) in can_teach})
        # people who can teach the subject first, then those with the least cover and teaching
        candidates.sort(key=lambda x: (not x["canTeach"], x["coverThisWeek"], x["load"], x["name"]))
        current = assigned.get((c["slot"], c["section_id"]))
        plan.append({
            "timetableId": c["id"], "period": c["slot"], "timing": timing(c["slot"]),
            "subjectId": c["subject_id"], "subjectCode": c["subject_code"], "subjectName": c["subject_name"],
            "sectionId": c["section_id"], "section": c["section"], "room": c["room"],
            "candidates": candidates,
            "substituteId": current["substitute_id"] if current else None,
        })
    return day, plan


def read_cover_choice(plan, chosen):
    """chosen = [{timetableId or (sectionId + period), substituteId}] -> checked list of
    (class, substitute). An empty substituteId means "no substitute" and is skipped."""
    if chosen in (None, ""):
        return []
    if not isinstance(chosen, list):
        raise ApiError("substitutes must be a list of {timetableId, substituteId}.")

    result, used = [], set()
    for item in chosen:
        if not isinstance(item, dict):
            raise ApiError("substitutes must be a list of {timetableId, substituteId}.")
        if item.get("substituteId") in (None, ""):
            continue
        substitute_id = whole_number(item.get("substituteId"), "substituteId", 1, 10**9)
        if item.get("timetableId"):
            timetable_id = whole_number(item["timetableId"], "timetableId", 1, 10**9)
            c = next((c for c in plan if c["timetableId"] == timetable_id), None)
        else:
            section_id = whole_number(item.get("sectionId"), "sectionId", 1, 10**9)
            period = whole_number(item.get("period"), "period", 1, 10)
            c = next((c for c in plan if c["sectionId"] == section_id and c["period"] == period), None)
        if c is None:
            raise ApiError("That class is not taught by this faculty on that day.")
        if (c["period"], c["sectionId"]) in used:
            raise ApiError(f"Period {c['period']} has more than one substitute.")
        person = next((p for p in c["candidates"] if p["id"] == substitute_id), None)
        if person is None:
            raise ApiError(f"Faculty {substitute_id} is not free to cover period {c['period']}.", 409)
        used.add((c["period"], c["sectionId"]))
        result.append((c, person))
    return result


def save_cover(conn, leave_id, date_text, choices):
    conn.execute("DELETE FROM substitutions WHERE leave_id = ?", (leave_id,))
    for c, person in choices:
        conn.execute("""INSERT INTO substitutions (leave_id, date, slot, section_id, substitute_id)
                        VALUES (?, ?, ?, ?, ?)""", (leave_id, date_text, c["period"], c["sectionId"], person["id"]))


def missing_cover_warning(plan, choices):
    covered = {(c["period"], c["sectionId"]) for c, _ in choices}
    missing = [f"P{c['period']} {c['subjectCode']} {c['section']}" for c in plan
               if (c["period"], c["sectionId"]) not in covered]
    return ["No substitute yet for: " + ", ".join(missing) + "."] if missing else []


# ------------------------------------------------------------------ routes
@api_bp.route("/substitutes")
def substitutes_get():
    """?facultyId=3&date=2026-12-01"""
    faculty_id = whole_number(request.args.get("facultyId"), "facultyId", 1, 10**9)
    a_date = parse_date(request.args.get("date"))
    with open_db() as conn:
        faculty = must_exist(conn, "faculty", faculty_id, "Faculty")
        leave = conn.execute("SELECT id FROM leaves WHERE faculty_id = ? AND date = ?",
                             (faculty_id, a_date.isoformat())).fetchone()
        day, plan = substitute_plan(conn, faculty_id, a_date, leave["id"] if leave else None)
    return ok({"facultyId": faculty_id, "faculty": faculty["name"], "date": a_date.isoformat(),
               "day": day, "leaveId": leave["id"] if leave else None, "classes": plan})


@api_bp.route("/leaves")
def leave_list():
    """Admin sees all leave (or ?facultyId=); a faculty user sees only their own.
    ?from=YYYY-MM-DD&to=YYYY-MM-DD limits the dates."""
    where, params = [], []
    faculty_id = request.args.get("facultyId", "").strip()
    if not is_admin():
        faculty_id = str(own_faculty_id())
    if faculty_id:
        where.append("l.faculty_id = ?")
        params.append(whole_number(faculty_id, "facultyId", 1, 10**9))
    for arg, sql in (("date", "l.date = ?"), ("from", "l.date >= ?"), ("to", "l.date <= ?")):
        if request.args.get(arg):
            where.append(sql)
            params.append(parse_date(request.args[arg]).isoformat())
    query = LEAVE_SQL + (" WHERE " + " AND ".join(where) if where else "") + " ORDER BY l.date DESC, l.id DESC"
    with open_db() as conn:
        return ok([leave_json(conn, r) for r in conn.execute(query, params).fetchall()])


@api_bp.route("/leaves", methods=["POST"])
def leave_create():
    """Body: {facultyId, date, reason, substitutes?: [{timetableId, substituteId}]}.
    A faculty user can only apply for their own leave (facultyId is ignored)."""
    data = read_body()
    faculty_id = whole_number(data.get("facultyId"), "facultyId", 1, 10**9) if is_admin() else own_faculty_id()
    a_date = parse_date(data.get("date"))
    reason = text(data.get("reason"), "Reason")

    with open_db() as conn:
        must_exist(conn, "faculty", faculty_id, "Faculty")
        if conn.execute("SELECT 1 FROM leaves WHERE faculty_id = ? AND date = ?",
                        (faculty_id, a_date.isoformat())).fetchone():
            raise ApiError("Leave is already saved for this faculty on that date.", 409)
        day, plan = substitute_plan(conn, faculty_id, a_date)
        choices = read_cover_choice(plan, data.get("substitutes")) if is_admin() else []
        cur = conn.execute("INSERT INTO leaves (faculty_id, date, reason) VALUES (?, ?, ?)",
                           (faculty_id, a_date.isoformat(), reason))
        save_cover(conn, cur.lastrowid, a_date.isoformat(), choices)
        conn.commit()
        leave = leave_json(conn, conn.execute(LEAVE_SQL + " WHERE l.id = ?", (cur.lastrowid,)).fetchone())

    warnings = missing_cover_warning(plan, choices) if is_admin() else []
    return ok(leave, 201, warnings=warnings)


@api_bp.route("/leaves/<int:leave_id>/cover")
def leave_cover_get(leave_id):
    """The classes of one leave, who could cover each, and who covers now."""
    with open_db() as conn:
        row = conn.execute(LEAVE_SQL + " WHERE l.id = ?", (leave_id,)).fetchone()
        if row is None:
            raise ApiError(f"Leave {leave_id} was not found.", 404)
        check_can_see_faculty(row["faculty_id"])
        day, plan = substitute_plan(conn, row["faculty_id"], parse_date(row["date"]), leave_id)
        return ok({"leave": leave_json(conn, row), "classes": plan})


@api_bp.route("/leaves/<int:leave_id>/cover", methods=["PUT"])
def leave_cover_save(leave_id):
    """Body: {substitutes: [{timetableId (or sectionId + period), substituteId}]}.
    Replaces the cover of this leave. Admin only."""
    data = read_body()
    with open_db() as conn:
        row = conn.execute(LEAVE_SQL + " WHERE l.id = ?", (leave_id,)).fetchone()
        if row is None:
            raise ApiError(f"Leave {leave_id} was not found.", 404)
        day, plan = substitute_plan(conn, row["faculty_id"], parse_date(row["date"]), leave_id)
        choices = read_cover_choice(plan, data.get("substitutes"))
        save_cover(conn, leave_id, row["date"], choices)
        conn.commit()
        return ok(leave_json(conn, row), warnings=missing_cover_warning(plan, choices))


@api_bp.route("/leaves/<int:leave_id>", methods=["DELETE"])
def leave_delete(leave_id):
    with open_db() as conn:
        leave = must_exist(conn, "leaves", leave_id, "Leave")
        check_can_see_faculty(leave["faculty_id"])
        conn.execute("DELETE FROM leaves WHERE id = ?", (leave_id,))   # its cover goes too
        conn.commit()
    return ok({"id": leave_id})
