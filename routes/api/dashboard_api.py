"""Admin Dashboard (admin-dashboard.html): numbers, clash alerts, workload, today's classes."""
from datetime import date

from flask import request

from timetable.slots import DAYS

from . import api_bp
from .clashes_api import find_clashes, find_warnings
from .common import day_name, ok, open_db, weekday_of
from .timetable_api import read_slots
from .week import apply_week, cover_needed, week_of
from .workload_api import workload_rows


def today_name():
    """Today's weekday, or Monday at the weekend."""
    today = weekday_of(date.today())
    return today if today in DAYS else DAYS[0]


@api_bp.route("/dashboard")
def dashboard_get():
    """?day=Tuesday shows that day instead of today."""
    day = day_name(request.args["day"]) if request.args.get("day") else today_name()
    with open_db() as conn:
        one = lambda sql, *params: conn.execute(sql, params).fetchone()[0]  # noqa: E731
        clashes = find_clashes(conn)
        counts = {
            "faculty": one("SELECT COUNT(*) FROM faculty"),
            "subjects": one("SELECT COUNT(*) FROM subjects"),
            "sections": one("SELECT COUNT(*) FROM sections"),
            "rooms": one("SELECT COUNT(*) FROM rooms"),
            "classesPerWeek": one("SELECT COUNT(*) FROM timetable WHERE subject_id IS NOT NULL"),
            "clashes": len(clashes),
            "warnings": len(find_warnings(conn)),
            "leavesToday": one("SELECT COUNT(*) FROM leaves WHERE date = ?", date.today().isoformat()),
        }
        week = week_of()
        today = apply_week(conn, read_slots(conn, "t.day = ? AND t.subject_id IS NOT NULL", (day,)), week)
        needs_cover = cover_needed(conn, week)
        counts["coverNeeded"] = len(needs_cover)
        workload = workload_rows(conn)
    return ok({"counts": counts, "clashes": clashes, "workload": workload,
               "today": {"day": day, "date": week["dates"][day], "classes": today},
               "week": week, "coverNeeded": needs_cover})
