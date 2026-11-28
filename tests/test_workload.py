"""Unit tests for the Member 4 workload calculations.

These tests use an in-memory SQLite database.  They do not open or change
the project's timetable.db file.
"""
import sqlite3
import unittest

from routes.workload import get_free_periods, get_workload_summary, slot_duration_minutes


class WorkloadTests(unittest.TestCase):
    def setUp(self):
        self.conn = sqlite3.connect(":memory:")
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript("""
            CREATE TABLE faculty (
                id INTEGER PRIMARY KEY,
                faculty_code TEXT,
                name TEXT NOT NULL,
                department TEXT NOT NULL,
                max_periods INTEGER NOT NULL
            );
            CREATE TABLE timetable (
                id INTEGER PRIMARY KEY,
                day TEXT NOT NULL,
                slot INTEGER NOT NULL,
                subject_id INTEGER,
                faculty_id INTEGER,
                room_id INTEGER,
                section_id INTEGER
            );
        """)
        self.conn.executemany("""
            INSERT INTO faculty (id, faculty_code, name, department, max_periods)
            VALUES (?, ?, ?, ?, ?)
        """, [
            (1, "F001", "Asha", "CSE", 2),
            (2, "F002", "Bala", "ECE", 16),
            (3, "F003", "Chitra", "IT", 1),
        ])
        self.conn.executemany("""
            INSERT INTO timetable (id, day, slot, subject_id, faculty_id, room_id, section_id)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, [
            (1, "Monday", 1, 1, 1, 1, 1),
            (2, "Tuesday", 5, 1, 1, 1, 1),
            (3, "Thursday", 6, 2, 3, 2, 2),
            (4, "Friday", 7, 2, 3, 2, 2),
            # Library periods deliberately have no faculty and must not count.
            (5, "Friday", 5, None, None, 1, 1),
        ])

    def tearDown(self):
        self.conn.close()

    def summary_by_name(self):
        return {item["name"]: item for item in get_workload_summary(self.conn)}

    def test_existing_slot_timings_are_fifty_minutes(self):
        self.assertEqual(slot_duration_minutes(1), 50)
        self.assertEqual(slot_duration_minutes(5), 50)
        self.assertEqual(slot_duration_minutes(7), 50)

    def test_calculates_periods_minutes_and_hours(self):
        asha = self.summary_by_name()["Asha"]
        self.assertEqual(asha["periods"], 2)
        self.assertEqual(asha["minutes"], 100)
        self.assertAlmostEqual(asha["hours"], 100 / 60)

    def test_includes_faculty_with_zero_scheduled_classes(self):
        bala = self.summary_by_name()["Bala"]
        self.assertEqual(bala["periods"], 0)
        self.assertEqual(bala["minutes"], 0)
        self.assertEqual(bala["hours"], 0)
        self.assertEqual(bala["status"], "No scheduled classes")

    def test_library_entry_with_null_faculty_is_not_counted(self):
        summary = self.summary_by_name()
        self.assertEqual(summary["Asha"]["periods"], 2)
        self.assertEqual(summary["Chitra"]["periods"], 2)

    def test_compares_periods_with_existing_maximum(self):
        summary = self.summary_by_name()
        self.assertEqual(summary["Asha"]["status"], "At limit")
        self.assertEqual(summary["Chitra"]["status"], "Over limit")

    def test_free_periods_use_only_valid_slots_and_total_their_minutes(self):
        # Monday has five valid slots. P6 and P7 must not be counted because
        # college is over, and breaks/lunch are not timetable slots.
        classes = [
            {"day": "Monday", "slot": 1},
            {"day": "Monday", "slot": 2},
            {"day": "Tuesday", "slot": 1},
            {"day": "Tuesday", "slot": 2},
            {"day": "Tuesday", "slot": 3},
            {"day": "Tuesday", "slot": 4},
            {"day": "Tuesday", "slot": 5},
            {"day": "Tuesday", "slot": 6},
            {"day": "Tuesday", "slot": 7},
            {"day": "Wednesday", "slot": 1},
            {"day": "Wednesday", "slot": 2},
            {"day": "Wednesday", "slot": 3},
            {"day": "Wednesday", "slot": 4},
            {"day": "Wednesday", "slot": 5},
            {"day": "Thursday", "slot": 1},
            {"day": "Thursday", "slot": 2},
            {"day": "Thursday", "slot": 3},
            {"day": "Thursday", "slot": 4},
            {"day": "Thursday", "slot": 5},
            {"day": "Thursday", "slot": 6},
            {"day": "Thursday", "slot": 7},
            {"day": "Friday", "slot": 1},
            {"day": "Friday", "slot": 2},
            {"day": "Friday", "slot": 3},
            {"day": "Friday", "slot": 4},
            {"day": "Friday", "slot": 5},
            {"day": "Friday", "slot": 6},
            {"day": "Friday", "slot": 7},
        ]

        free_periods, free_minutes = get_free_periods(classes)

        self.assertEqual([item["slot"] for item in free_periods["Monday"]], [3, 4, 5])
        self.assertNotIn(6, [item["slot"] for item in free_periods["Monday"]])
        self.assertNotIn(7, [item["slot"] for item in free_periods["Monday"]])
        self.assertEqual(free_periods["Tuesday"], [])
        self.assertEqual(free_minutes, 150)
        self.assertEqual(free_minutes / 60, 2.5)


if __name__ == "__main__":
    unittest.main()
