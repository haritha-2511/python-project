"""
LEAVE DATA - staff leave already recorded.

Each row: (faculty email, date YYYY-MM-DD, reason)
Reason is one of: Sick leave, Casual leave, On duty.
Substitutes are chosen on the Staff Leave page after the timetable is generated.
"""

LEAVES = [
    ("divya@college.edu", "2026-11-20", "Casual leave"),
    ("ravi@college.edu", "2026-11-27", "On duty"),
    ("priya@college.edu", "2026-12-10", "Casual leave"),
    ("arun@college.edu", "2026-12-15", "Sick leave"),
    ("senthil@college.edu", "2026-12-18", "On duty"),
]
