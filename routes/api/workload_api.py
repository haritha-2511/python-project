"""Workload Summary (workload.html) and My Workload on faculty-dashboard.html.

Reuses the period counting of routes/workload.py (Member 4). One timetable
period counts as one teaching hour, the same unit as the faculty maximum.
"""
from flask import request

from routes.workload import get_faculty_timetable, get_free_periods, get_workload_summary

from . import api_bp
from .common import ApiError, check_can_see_faculty, department, ok, open_db
from .week import week_of

UNDERLOADED_BELOW = 0.6   # less than 60% of the maximum


def workload_status(total, maximum):
    if total > maximum:
        return "Overloaded"
    if total < UNDERLOADED_BELOW * maximum:
        return "Underloaded"
    return "Optimal"


def workload_rows(conn, dept=None):
    split = {}
    for r in conn.execute("""SELECT faculty_id, slot_type, COUNT(*) AS n FROM timetable
                             WHERE faculty_id IS NOT NULL GROUP BY faculty_id, slot_type"""):
        split.setdefault(r["faculty_id"], {})[r["slot_type"]] = r["n"]

    rows = []
    for item in get_workload_summary(conn):
        if dept and item["department"] != dept:
            continue
        total, maximum = item["periods"], item["max_periods"]
        counts = split.get(item["id"], {})
        rows.append({
            "facultyId": item["id"],
            "code": item["faculty_code"],
            "name": item["name"],
            "department": item["department"],
            "theory": counts.get("Theory", 0),
            "lab": counts.get("Lab", 0),
            "total": total,
            "max": maximum,
            "utilisation": round(total * 100 / maximum) if maximum else 0,
            "status": workload_status(total, maximum),
            "teachingMinutes": item["minutes"],
        })
    return rows


@api_bp.route("/workload")
def workload_list():
    dept = request.args.get("department", "").strip()
    with open_db() as conn:
        rows = workload_rows(conn, department(dept) if dept else None)
    summary = {status: sum(1 for r in rows if r["status"] == status)
               for status in ("Overloaded", "Optimal", "Underloaded")}
    return ok({"faculty": rows, "summary": summary})


@api_bp.route("/workload/<int:faculty_id>")
def workload_one(faculty_id):
    check_can_see_faculty(faculty_id)
    with open_db() as conn:
        faculty, classes = get_faculty_timetable(conn, faculty_id)
        if faculty is None:
            raise ApiError(f"Faculty {faculty_id} was not found.", 404)
        row = next(r for r in workload_rows(conn) if r["facultyId"] == faculty_id)
        subject_wise = conn.execute("""
            SELECT s.code, s.name, sec.name AS section, COUNT(*) AS periods,
                   SUM(t.slot_type = 'Lab') AS lab
            FROM timetable t JOIN subjects s ON s.id = t.subject_id JOIN sections sec ON sec.id = t.section_id
            WHERE t.faculty_id = ? GROUP BY s.id, sec.id ORDER BY s.code, sec.name""", (faculty_id,)).fetchall()

        # cover duty is extra work this week; it is not part of the weekly load
        week = week_of()
        cover_this_week = conn.execute("""SELECT COUNT(*) FROM substitutions WHERE substitute_id = ?
                                          AND date BETWEEN ? AND ?""",
                                       (faculty_id, week["start"], week["end"])).fetchone()[0]

    free_periods, free_minutes = get_free_periods(classes)
    return ok({
        **row,
        "coverThisWeek": cover_this_week,
        "subjectWise": [{"subjectCode": r["code"], "subjectName": r["name"], "section": r["section"],
                         "hours": r["periods"], "labHours": r["lab"]} for r in subject_wise],
        "freePeriods": free_periods,
        "freeHours": round(free_minutes / 60, 2),
    })
