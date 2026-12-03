"""Login, logout and "who am I" for the login page and the faculty dashboard."""
from flask import session
from werkzeug.security import check_password_hash

from . import api_bp
from .common import ApiError, ok, open_db, read_body

USER_SQL = """SELECT u.id, u.username, u.password_hash, u.role, u.faculty_id, f.name AS faculty_name
              FROM users u LEFT JOIN faculty f ON f.id = u.faculty_id"""


def user_json(user):
    return {
        "id": user["id"],
        "username": user["username"],
        "role": user["role"],
        "facultyId": user["faculty_id"],
        "name": user["faculty_name"] or "Administrator",
    }


@api_bp.route("/login", methods=["POST"])
def login():
    """Body: {username, password, role}. role ('admin' / 'faculty') is optional."""
    data = read_body()
    username = str(data.get("username", "")).strip()
    password = str(data.get("password", ""))
    role = str(data.get("role", "")).strip().lower()
    if not username or not password:
        raise ApiError("Enter your username and password.")

    with open_db() as conn:
        user = conn.execute(USER_SQL + " WHERE u.username = ?", (username,)).fetchone()

    if user is None or not check_password_hash(user["password_hash"], password) \
            or (role and role != user["role"]):
        raise ApiError("Wrong username, password or role.", 401)

    session.clear()
    session["user_id"] = user["id"]
    session["role"] = user["role"]
    session["faculty_id"] = user["faculty_id"]
    return ok(user_json(user))


@api_bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return ok()


@api_bp.route("/me")
def me():
    with open_db() as conn:
        user = conn.execute(USER_SQL + " WHERE u.id = ?", (session["user_id"],)).fetchone()
    if user is None:
        session.clear()
        raise ApiError("Please log in first.", 401)
    return ok(user_json(user))
