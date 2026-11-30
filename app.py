"""Application entry point for the Timetable and Faculty Workload System."""
import os
from pathlib import Path

from flask import Flask, jsonify, redirect, request

from db import init_db
from routes.admin import admin_bp
from routes.api import api_bp
from routes.workload import workload_bp
from timetable.routes import timetable_bp

# The HTML/CSS/JS pages made by the frontend team
FRONT_DIR = Path(__file__).parent / "front"


def create_app():
    """Create the Flask application and connect the existing modules."""
    # static_url_path="" serves front/index.html at /index.html, front/css/style.css
    # at /css/style.css and so on. The pages and the API share one address, so the
    # browser needs no CORS setup.
    app = Flask(__name__, template_folder="templates",
                static_folder=str(FRONT_DIR), static_url_path="")

    # This fallback is only for local development. Set FLASK_SECRET_KEY before
    # deploying the project anywhere shared or public.
    app.config["SECRET_KEY"] = os.environ.get(
        "FLASK_SECRET_KEY", "local-development-secret-key"
    )

    # JSON API used by the pages in front/ (see API.md)
    app.register_blueprint(api_bp, url_prefix="/api")

    # Older server-rendered pages. They still work while the front/ pages are
    # being connected to the API.
    # Member 2's blueprint has routes beginning at '/', so it receives the
    # prefix here. Timetable and workload already define their own prefixes.
    app.register_blueprint(admin_bp, url_prefix="/admin")
    app.register_blueprint(timetable_bp)
    app.register_blueprint(workload_bp)

    # Creates the tables if needed, adds new columns to an older database,
    # and seeds the fixed college data and the demo logins. Safe to call again.
    init_db()

    @app.route("/")
    def home():
        """Open the login page from the application root."""
        return redirect("/index.html")

    @app.route("/favicon.ico")
    def favicon():
        """Browsers ask for this on every page; there is no icon file."""
        return "", 204

    @app.errorhandler(404)
    def not_found(error):
        if request.path.startswith("/api/"):
            return jsonify({"ok": False, "message": "No such API: " + request.path}), 404
        return error

    @app.errorhandler(405)
    def wrong_method(error):
        if request.path.startswith("/api/"):
            return jsonify({"ok": False, "message": f"{request.method} is not allowed on {request.path}"}), 405
        return error

    return app


app = create_app()


if __name__ == "__main__":
    app.run(debug=True)
