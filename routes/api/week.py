"""Dated weeks on top of the weekly timetable.

The timetable is a weekly pattern (every Tuesday P1 ...). Leave is for one
date. These helpers put the two together for a real week:
  * classes whose teacher is on leave that date are marked, with their substitute
  * a substitute sees the extra classes they cover that week
"""
from datetime import date, timedelta

from timetable.slots import DAYS

from .common import ApiError, parse_date


def week_of(value=None):
    """Any date (text or date) -> {"start": Monday, "dates": {"Monday": "2026-11-30", ...}}.
    At the weekend the next week is used."""
    a_date = value if isinstance(value, date) else (parse_date(value) if value else date.today())
    if a_date.weekday() >= 5:
        a_date += timedelta(days=7 - a_date.weekday())
    monday = a_date - timedelta(days=a_date.weekday())
    dates = {day: (monday + timedelta(days=i)).isoformat() for i, day in enumerate(DAYS)}
    return {"start": monday.isoformat(), "end": dates[DAYS[-1]], "dates": dates}


def read_week(args):
    """?week=2026-12-01 -> week dict, or None for the plain weekly pattern."""
    value = args.get("week", "").strip()
    if not value:
        return None
    try:
        return week_of(value)
    except ApiError:
        raise ApiError("week must be a date in the format YYYY-MM-DD.")


def leaves_in_week(conn, week):
    """{(faculty_id, date): leave row} for the week."""
    rows = conn.execute("""SELECT l.id, l.faculty_id, l.date, l.reason, f.name AS faculty
                           FROM leaves l JOIN faculty f ON f.id = l.faculty_id
                           WHERE l.date BETWEEN ? AND ?""", (week["start"], week["end"])).fetchall()
    return {(r["faculty_id"], r["date"]): r for r in rows}


def cover_in_week(conn, week):
    """{(date, period, section_id): substitution row} for the week."""
    rows = conn.execute("""SELECT s.*, f.name AS substitute, l.faculty_id AS absent_id
                           FROM substitutions s
                           JOIN faculty f ON f.id = s.substitute_id
                           JOIN leaves l ON l.id = s.leave_id
                           WHERE s.date BETWEEN ? AND ?""", (week["start"], week["end"])).fetchall()
    return {(r["date"], r["slot"], r["section_id"]): r for r in rows}


def apply_week(conn, slots, week, view_kind=None, view_id=None):
    """Add date, leave and cover details to the slots (from slot_json) for one week.
    For a faculty view, the classes that faculty covers that week are added too."""
    from .timetable_api import SLOT_SQL, slot_json

    leaves = leaves_in_week(conn, week)
    cover = cover_in_week(conn, week)

    for s in slots:
        s["date"] = week["dates"].get(s["day"])
        leave = leaves.get((s["facultyId"], s["date"])) if s["facultyId"] else None
        s["onLeave"] = leave is not None
        if leave:
            sub = cover.get((s["date"], s["period"], s["sectionId"]))
            # the cover must belong to this teacher's leave
            if sub and sub["absent_id"] != s["facultyId"]:
                sub = None
            s["leaveId"] = leave["id"]
            s["leaveReason"] = leave["reason"]
            s["substituteId"] = sub["substitute_id"] if sub else None
            s["substitute"] = sub["substitute"] if sub else ""

    if view_kind == "faculty":
        day_of = {d: day for day, d in week["dates"].items()}
        for sub in cover.values():
            if sub["substitute_id"] != view_id:
                continue
            day = day_of.get(sub["date"])
            row = conn.execute(SLOT_SQL + " WHERE t.section_id = ? AND t.day = ? AND t.slot = ? AND t.faculty_id = ?",
                               (sub["section_id"], day, sub["slot"], sub["absent_id"])).fetchone()
            if row is None:            # the class moved when the timetable was generated again
                continue
            extra = slot_json(row)
            extra.update(id=None, patternId=row["id"], date=sub["date"], isCover=True,
                         coverFor=row["faculty"], onLeave=False, leaveId=sub["leave_id"])
            slots.append(extra)
    return slots


def cover_needed(conn, week):
    """Classes in the week whose teacher is on leave and nobody covers yet."""
    from .timetable_api import read_slots
    slots = apply_week(conn, read_slots(conn, "t.faculty_id IS NOT NULL"), week)
    return [s for s in slots if s.get("onLeave") and not s.get("substituteId")]
