"""Small helpers shared by every /api route.

Every API answer has the same shape so the frontend can handle it the same way:
    success -> {"ok": true,  "data": ...}            (sometimes also "warnings": [...])
    failure -> {"ok": false, "message": "what went wrong"}
"""
from contextlib import closing
from datetime import date

from flask import jsonify, request, session

from db import get_db
from seed_data import DEPARTMENTS
from timetable.slots import DAYS, TIMINGS

SH = "Science & Humanities"

# The frontend dropdowns use some short names. They all belong to S&H here.
DEPARTMENT_ALIASES = {"Maths": SH, "Mathematics": SH, "English": SH, "Science": SH, "S&H": SH}

DESIGNATIONS = ["Professor", "Associate Professor", "Assistant Professor"]

# date.weekday() -> 0 = Monday ... 6 = Sunday
WEEKDAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


class ApiError(Exception):
    """Raise this inside a route to send {"ok": false, "message": ...}."""

    def __init__(self, message, status=400):
        super().__init__(message)
        self.message = message
        self.status = status


def ok(data=None, status=200, **extra):
    answer = {"ok": True}
    if data is not None:
        answer["data"] = data
    answer.update(extra)
    return jsonify(answer), status


def open_db():
    """Use as: with open_db() as conn: ...  (the connection is closed afterwards)."""
    return closing(get_db())


def read_body():
    """The request body as a dict. Accepts JSON or a normal HTML form post."""
    if request.is_json:
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            raise ApiError("The request body must be a JSON object.")
        return data
    data = {}
    for key in request.form:
        values = request.form.getlist(key)
        data[key] = values if len(values) > 1 else values[0]
    return data


# ------------------------------------------------------------- value checks
def text(value, label, required=True, max_length=100):
    value = "" if value is None else str(value).strip()
    if required and not value:
        raise ApiError(f"{label} is required.")
    if len(value) > max_length:
        raise ApiError(f"{label} must be at most {max_length} characters.")
    return value


def whole_number(value, label, low, high):
    value = "" if value is None else str(value).strip()
    if not value.isdigit():
        raise ApiError(f"{label} must be a whole number.")
    number = int(value)
    if not low <= number <= high:
        raise ApiError(f"{label} must be a number from {low} to {high}.")
    return number


def id_list(value, label="ids"):
    """Accepts [1, 2], ["1", "2"] or "1,2". Returns a sorted list without duplicates."""
    if value is None or value == "":
        return []
    if isinstance(value, str):
        value = value.split(",")
    if not isinstance(value, list):
        value = [value]
    ids = set()
    for item in value:
        item = str(item).strip()
        if not item.isdigit():
            raise ApiError(f"{label} must be a list of numbers.")
        ids.add(int(item))
    return sorted(ids)


def department(value):
    value = "" if value is None else str(value).strip()
    value = DEPARTMENT_ALIASES.get(value, value)
    if value not in DEPARTMENTS:
        raise ApiError("Department must be one of: " + ", ".join(DEPARTMENTS) + ".")
    return value


def day_name(value):
    """'Mon', 'monday' or 'Monday' -> 'Monday'."""
    value = "" if value is None else str(value).strip().lower()
    for day in DAYS:
        if value in (day.lower(), day[:3].lower()):
            return day
    raise ApiError("Day must be one of: " + ", ".join(DAYS) + ".")


def parse_date(value):
    try:
        return date.fromisoformat(str(value).strip())
    except (TypeError, ValueError):
        raise ApiError("Date must be in the format YYYY-MM-DD.")


def weekday_of(a_date):
    return WEEKDAY_NAMES[a_date.weekday()]


def day_order(day):
    return DAYS.index(day) if day in DAYS else len(DAYS)


def find_id(conn, table, value, label):
    """Find a row id by number or by name, e.g. section=3 or section=CSE-A."""
    value = "" if value is None else str(value).strip()
    if value.isdigit():
        row = conn.execute(f"SELECT id FROM {table} WHERE id = ?", (int(value),)).fetchone()
    else:
        row = conn.execute(f"SELECT id FROM {table} WHERE lower(name) = lower(?)", (value,)).fetchone()
    if row is None:
        raise ApiError(f"{label} '{value}' was not found.", 404)
    return row["id"]


def must_exist(conn, table, row_id, label):
    row = conn.execute(f"SELECT * FROM {table} WHERE id = ?", (row_id,)).fetchone()
    if row is None:
        raise ApiError(f"{label} {row_id} was not found.", 404)
    return row


def timing(period):
    return TIMINGS.get(period, "")


# ------------------------------------------------------------------- session
def is_admin():
    return session.get("role") == "admin"


def own_faculty_id():
    return session.get("faculty_id")


def check_can_see_faculty(faculty_id):
    """A faculty user may only see their own personal data."""
    if not is_admin() and own_faculty_id() != faculty_id:
        raise ApiError("You can only see your own data.", 403)
