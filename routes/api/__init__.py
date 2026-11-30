"""JSON API used by the HTML pages in the front/ folder.

All URLs start with /api. The list of endpoints is in API.md.

Rules checked before every request:
  * you must be logged in (except for POST /api/login)
  * a faculty user can read data, but can only change their own leave
"""
import sqlite3

from flask import Blueprint, jsonify, request, session

from .common import ApiError

api_bp = Blueprint("api", __name__)

PUBLIC_ENDPOINTS = {"api.login"}
FACULTY_CAN_CHANGE = {"api.logout", "api.leave_create", "api.leave_delete"}


@api_bp.before_request
def check_login():
    if request.endpoint in PUBLIC_ENDPOINTS:
        return None
    if "user_id" not in session:
        return jsonify({"ok": False, "message": "Please log in first."}), 401
    if session.get("role") != "admin" and request.method not in ("GET", "HEAD") \
            and request.endpoint not in FACULTY_CAN_CHANGE:
        return jsonify({"ok": False, "message": "Only the administrator can do this."}), 403
    return None


@api_bp.errorhandler(ApiError)
def api_error(error):
    return jsonify({"ok": False, "message": error.message}), error.status


@api_bp.errorhandler(sqlite3.IntegrityError)
def integrity_error(error):
    return jsonify({"ok": False, "message": "This change conflicts with existing data: " + str(error)}), 409


# The route modules add their routes to api_bp when they are imported.
from . import (auth, clashes_api, dashboard_api, leave_api, master_data,  # noqa: E402,F401
               reports_api, settings_api, timetable_api, workload_api)
