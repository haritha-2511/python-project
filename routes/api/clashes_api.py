"""Clash report (clashes.html) and the clash alerts on the dashboard.

Clash   = two classes that cannot both happen (same faculty, room or section
          at the same day and period).
Warning = allowed, but something the admin should look at.
"""
from . import api_bp
from .common import day_order, ok, open_db

CLASH_TYPES = (
    # (key column, name column, type label)
    ("faculty_id", "faculty", "Faculty clash"),
    ("room_id", "room", "Room clash"),
    ("section_id", "section", "Section clash"),
)
KIND = {"faculty_id": "faculty", "room_id": "room", "section_id": "section"}


def find_clashes(conn):
    from .timetable_api import SLOT_SQL
    rows = conn.execute(SLOT_SQL).fetchall()

    clashes = []
    for key, name, label in CLASH_TYPES:
        groups = {}
        for r in rows:
            if r[key] is not None:
                groups.setdefault((r["day"], r["slot"], r[key]), []).append(r)
        for (day, period, _), group in groups.items():
            if len(group) < 2:
                continue
            who = group[0][name]
            if key == "section_id":
                what = " and ".join(r["subject_code"] or "Library" for r in group)
                details = f"{who} has {what} at the same time"
            else:
                what = " and ".join(r["section"] or "?" for r in group)
                place = "Room " if key == "room_id" else ""
                details = f"{place}{who} is booked for {what}"
            clashes.append({
                "type": label, "day": day, "period": period,
                "kind": KIND[key], "id": group[0][key], "name": who,
                "details": f"{details} on {day}, Period {period}",
                "slotIds": [r["id"] for r in group],
            })
    clashes.sort(key=lambda c: (day_order(c["day"]), c["period"], c["type"]))
    return clashes


def clash_slot_ids(conn):
    return {slot_id for clash in find_clashes(conn) for slot_id in clash["slotIds"]}


def find_warnings(conn):
    warnings = []

    for r in conn.execute("""
            SELECT DISTINCT r.name AS room, r.capacity, sec.name AS section, sec.strength
            FROM timetable t JOIN rooms r ON r.id = t.room_id JOIN sections sec ON sec.id = t.section_id
            WHERE r.capacity < sec.strength ORDER BY sec.name"""):
        warnings.append({"type": "Room too small",
                         "details": f"Room {r['room']} holds {r['capacity']} but {r['section']} "
                                    f"has {r['strength']} students"})

    # Lab subjects with lab type CLASSROOM are meant to be held in the classroom.
    for r in conn.execute("""
            SELECT DISTINCT sec.name AS section, s.code, r.name AS room
            FROM timetable t JOIN rooms r ON r.id = t.room_id JOIN subjects s ON s.id = t.subject_id
            JOIN sections sec ON sec.id = t.section_id
            WHERE t.slot_type = 'Lab' AND r.room_type != 'Lab' AND s.lab_type != 'CLASSROOM'
            ORDER BY sec.name"""):
        warnings.append({"type": "Lab not in a lab",
                         "details": f"{r['section']} - {r['code']} lab is in Room {r['room']}, not a lab"})

    for r in conn.execute("""
            SELECT f.name, f.max_periods, COUNT(t.id) AS total
            FROM faculty f JOIN timetable t ON t.faculty_id = f.id
            GROUP BY f.id HAVING COUNT(t.id) > f.max_periods ORDER BY f.name"""):
        warnings.append({"type": "Faculty overloaded",
                         "details": f"{r['name']} has {r['total']} periods (maximum {r['max_periods']})"})

    for r in conn.execute("""
            SELECT sec.name AS section, s.code, s.theory_periods + s.lab_periods AS required,
                   (SELECT COUNT(*) FROM timetable t
                    WHERE t.section_id = sec.id AND t.subject_id = s.id) AS assigned
            FROM sections sec JOIN section_subjects ss ON ss.section_id = sec.id
            JOIN subjects s ON s.id = ss.subject_id ORDER BY sec.id, s.code"""):
        if r["assigned"] < r["required"]:
            warnings.append({"type": "Subject short of periods",
                             "details": f"{r['section']} - {r['code']} has {r['assigned']} of "
                                        f"{r['required']} periods"})
    return warnings


@api_bp.route("/clashes")
def clashes_get():
    with open_db() as conn:
        clashes = find_clashes(conn)
        warnings = find_warnings(conn)
    return ok({"clashes": clashes, "warnings": warnings,
               "clashCount": len(clashes), "warningCount": len(warnings)})
