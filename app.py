"""Application entry point for the Timetable and Faculty Workload System."""
import os

from flask import Flask, redirect, url_for

from db import init_db
from routes.admin import admin_bp
from routes.workload import workload_bp
from timetable.routes import timetable_bp


def create_app():
    """Create the Flask application and connect the existing modules."""
    app = Flask(__name__, template_folder="templates")

    # This fallback is only for local development. Set FLASK_SECRET_KEY before
    # deploying the project anywhere shared or public.
    app.config["SECRET_KEY"] = os.environ.get(
        "FLASK_SECRET_KEY", "local-development-secret-key"
    )

    # Member 2's blueprint has routes beginning at '/', so it receives the
    # prefix here. Timetable and workload already define their own prefixes.
    app.register_blueprint(admin_bp, url_prefix="/admin")
    app.register_blueprint(timetable_bp)
    app.register_blueprint(workload_bp)

    # Creates the existing tables if needed and seeds the fixed college data.
    # init_db() is safe to call again because the shared schema uses
    # CREATE TABLE IF NOT EXISTS and the seeder checks for existing sections.
    init_db()

    @app.route("/")
    def home():
        """Open the admin dashboard from the application root."""
        return redirect(url_for("admin.index"))

    return app


app = create_app()


if __name__ == "__main__":
    app.run(debug=True)
