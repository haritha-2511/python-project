"""Checks that the faculty data gives a perfect timetable.

Run from the project folder:
    python -m faculty_data.check                 (a brand-new database)
    python -m faculty_data.check timetable.db    (a COPY of an existing database)

It works on a temporary database (your timetable.db is never changed),
generates the timetable and prints any unallocated subject, generator
problem, clash or warning. "OK - perfect timetable" means there are none.
"""
import os
import shutil
import sys
import tempfile


def main(existing_db=None):
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        os.environ["TIMETABLE_DB_PATH"] = os.path.join(folder, "check.db")
        if existing_db:
            shutil.copy(existing_db, os.environ["TIMETABLE_DB_PATH"])

        from contextlib import closing

        from allocation import run_allocation
        from db import get_db, init_db
        from routes.api.clashes_api import find_clashes, find_warnings
        from timetable.data_loader import get_data
        from timetable.generator import generate
        from timetable.saver import save_timetable

        init_db()
        with closing(get_db()) as conn:
            allocation = run_allocation(conn)
            conn.commit()
        schedule, problems = generate(get_data())
        saved = save_timetable(schedule)
        with closing(get_db()) as conn:
            clashes = find_clashes(conn)
            warnings = find_warnings(conn)
            faculty = conn.execute("SELECT COUNT(*) FROM faculty").fetchone()[0]

    print(f"{faculty} faculty, {allocation['assigned']} section-subjects allocated, {saved} periods saved")
    issues = ([f"not allocated: {u['section']} {u['code']} - {u['reason']}" for u in allocation["unallocated"]] +
              [f"problem: {p}" for p in problems] +
              [f"clash: {c['details']}" for c in clashes] +
              [f"warning: {w['type']} - {w['details']}" for w in warnings])
    for line in issues:
        print("  " + line)
    print("OK - perfect timetable" if not issues else f"{len(issues)} issues")
    return 1 if issues else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else None))
