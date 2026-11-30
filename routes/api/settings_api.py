"""Time slots and working days (settings.html). Read-only for now.

The values come from timetable/slots.py, which is what the timetable generator
uses. To change them, edit that file.
"""
from seed_data import DEPARTMENTS, LAB_TYPES
from timetable.slots import BREAKS, DAY_PERIODS, DAYS, LAB_PAIRS, PERIODS, TIMINGS

from . import api_bp
from .common import DESIGNATIONS, ApiError, ok


def to_24_hour(clock):
    """'01:40' -> '13:40'. College runs 08:10 - 15:30, so hours below 8 are afternoon."""
    hours, minutes = clock.split(":")
    hours = int(hours)
    if hours < 8:
        hours += 12
    return f"{hours:02d}:{minutes}"


def settings_json():
    periods = []
    for number in PERIODS:
        start, end = TIMINGS[number].split(" - ")
        periods.append({"no": number, "start": to_24_hour(start), "end": to_24_hour(end),
                        "label": f"P{number}"})
    return {
        "days": DAYS,
        "periods": periods,
        "dayPeriods": DAY_PERIODS,
        "breaks": [{"afterPeriod": after, "label": label} for after, label in sorted(BREAKS.items())],
        "labPairs": [list(pair) for pair in LAB_PAIRS],
    }


@api_bp.route("/settings")
def settings_get():
    return ok(settings_json())


@api_bp.route("/settings", methods=["PUT"])
def settings_update():
    raise ApiError("Time slots are read-only for now. They are set in timetable/slots.py.", 501)


@api_bp.route("/options")
def options_get():
    """Values for the dropdowns on the forms."""
    return ok({
        "departments": DEPARTMENTS,
        "designations": DESIGNATIONS,
        "roomTypes": ["Classroom", "Lab"],
        "labTypes": [{"value": key, "label": label} for key, label in LAB_TYPES.items()],
        "leaveReasons": ["Sick leave", "Casual leave", "On duty"],
        "days": DAYS,
    })
