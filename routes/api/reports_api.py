"""Timetable Reports (reports.html) and every CSV download button."""
import csv
import io

from flask import Response, request

from . import api_bp
from .common import ApiError, department, ok, open_db
from .timetable_api import read_slots, timetable_filter
from .workload_api import workload_rows

REPORT_TYPES = {
    # type: (table, timetable column, order)
    "sections": ("sections", "section_id", "id"),
    "faculty": ("faculty", "faculty_id", "name"),
    "rooms": ("rooms", "room_id", "name"),
}

SLOT_CSV_HEADER = ["Day", "Period", "Time", "Section", "Subject code", "Subject", "Type", "Faculty", "Room"]


def slot_csv_row(s):
    return [s["day"], s["period"], s["timing"], s["section"], s["subjectCode"], s["subjectName"],
            s["slotType"], s["faculty"], s["room"]]


def csv_download(filename, header, rows):
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(header)
    writer.writerows(rows)
    # ﻿ lets Excel open the file as UTF-8
    return Response("﻿" + out.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="{filename}"'})


def report_type():
    kind = request.args.get("type", "sections").strip().lower()
    if kind not in REPORT_TYPES:
        raise ApiError("type must be one of: " + ", ".join(REPORT_TYPES) + ".")
    return kind


def build_report(conn, kind):
    table, column, order = REPORT_TYPES[kind]
    report = []
    for row in conn.execute(f"SELECT id, name FROM {table} ORDER BY {order}"):
        report.append({"id": row["id"], "name": row["name"],
                       "slots": read_slots(conn, f"t.{column} = ?", (row["id"],))})
    return report


@api_bp.route("/reports")
def reports_get():
    """?type=sections | faculty | rooms -> one timetable per section / faculty / room."""
    kind = report_type()
    with open_db() as conn:
        return ok({"type": kind, "timetables": build_report(conn, kind)})


@api_bp.route("/reports/csv")
def reports_csv():
    kind = report_type()
    with open_db() as conn:
        report = build_report(conn, kind)
    label = {"sections": "Timetable of", "faculty": "Faculty", "rooms": "Room"}[kind]
    rows = [[t["name"]] + slot_csv_row(s) for t in report for s in t["slots"]]
    return csv_download(f"timetables-{kind}.csv", [label] + SLOT_CSV_HEADER, rows)


@api_bp.route("/timetable/csv")
def timetable_csv():
    """Same filters as GET /api/timetable (?section= / ?faculty= / ?room=)."""
    with open_db() as conn:
        kind, _, name, where, params = timetable_filter(conn, request.args)
        slots = read_slots(conn, where, params)
    filename = "timetable.csv" if kind == "all" else f"timetable-{kind}-{name}.csv".replace(" ", "_")
    return csv_download(filename, SLOT_CSV_HEADER, [slot_csv_row(s) for s in slots])


@api_bp.route("/workload/csv")
def workload_csv():
    dept = request.args.get("department", "").strip()
    with open_db() as conn:
        rows = workload_rows(conn, department(dept) if dept else None)
    header = ["Code", "Faculty", "Department", "Theory", "Lab", "Total", "Max", "Utilisation %", "Status"]
    return csv_download("workload.csv", header,
                        [[r["code"], r["name"], r["department"], r["theory"], r["lab"], r["total"], r["max"],
                          r["utilisation"], r["status"]] for r in rows])
