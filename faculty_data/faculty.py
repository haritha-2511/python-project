"""
FACULTY DATA - the teaching staff of the college.

Each row is one faculty member:
    (name, email, department, designation, max hours per week, subject codes they can teach)

* The email is also their login name. Every faculty can sign in with
  DEFAULT_PASSWORD (change it from the Faculty page).
* Subject codes must exist in seed_data.SUBJECTS.
* The numbers are chosen so that "Generate timetable" can allocate every
  section-subject and fill every period without clashes or overloads.
  If you change them, run:  python -m faculty_data.check
"""

DEFAULT_PASSWORD = "faculty123"

SH = "Science & Humanities"

FACULTY = [
    # ---------------- Science & Humanities: Mathematics
    ("Dr. Lakshmi Narayanan", "lakshmi@college.edu", SH, "Professor", 16, ["MA101", "MA102"]),
    ("Mr. Arun Kumar", "arun@college.edu", SH, "Assistant Professor", 18, ["MA101", "MA102"]),
    ("Dr. Meena Sundaram", "meena@college.edu", SH, "Associate Professor", 16, ["MA101", "MA102"]),
    ("Ms. Kavitha Rajan", "kavitha@college.edu", SH, "Assistant Professor", 18, ["MA101", "MA102"]),

    # ---------------- Science & Humanities: Physics and Chemistry
    ("Dr. Ravi Shankar", "ravi@college.edu", SH, "Professor", 16, ["PH101", "PH102"]),
    ("Dr. Suresh Babu", "suresh@college.edu", SH, "Associate Professor", 16, ["PH101", "PH102"]),
    ("Ms. Deepa Krishnan", "deepa@college.edu", SH, "Assistant Professor", 18, ["PH101", "PH102"]),
    ("Mr. Vignesh Kumar", "vignesh@college.edu", SH, "Assistant Professor", 18, ["PH101", "PH102"]),
    ("Dr. Revathi Mohan", "revathi@college.edu", SH, "Associate Professor", 16, ["CY101", "PH101"]),

    # ---------------- Science & Humanities: English and Ethics
    ("Ms. Divya Srinivasan", "divya@college.edu", SH, "Assistant Professor", 18, ["HS101", "HS102"]),
    ("Dr. Anitha Raman", "anitha@college.edu", SH, "Professor", 16, ["HS101", "HS103"]),
    ("Ms. Nandhini Ravi", "nandhini@college.edu", SH, "Assistant Professor", 18, ["HS101", "HS102", "HS103"]),
    ("Mr. Prakash Iyer", "prakash@college.edu", SH, "Assistant Professor", 18, ["HS101", "HS103"]),

    # ---------------- Mechanical
    ("Dr. Senthil Kumar", "senthil@college.edu", "Mechanical", "Professor", 16, ["ME101", "ME102", "ME103"]),
    ("Mr. Karthik Raja", "karthik@college.edu", "Mechanical", "Assistant Professor", 18, ["ME101", "ME103"]),
    ("Mr. Ganesh Murthy", "ganesh@college.edu", "Mechanical", "Assistant Professor", 18, ["ME102", "ME103"]),

    # ---------------- EEE
    ("Dr. Saravanan Pillai", "saravanan@college.edu", "EEE", "Professor", 16, ["EE101", "EE102", "EE103"]),
    ("Ms. Priyanka Devi", "priyanka@college.edu", "EEE", "Assistant Professor", 18, ["EE101", "EE102", "EE103"]),

    # ---------------- ECE
    ("Dr. Ramesh Chandran", "ramesh@college.edu", "ECE", "Professor", 16, ["EC101", "EC102", "EC104"]),
    ("Ms. Sangeetha Mani", "sangeetha@college.edu", "ECE", "Associate Professor", 16, ["EC101", "EC103", "EC104"]),
    ("Mr. Harish Balaji", "harish@college.edu", "ECE", "Assistant Professor", 18, ["EC102", "EC103"]),

    # ---------------- CSE
    ("Ms. Priya Venkatesh", "priya@college.edu", "CSE", "Assistant Professor", 16, ["CS101", "CS102"]),
    ("Dr. Karthikeyan Subramanian", "karthikeyan@college.edu", "CSE", "Professor", 16, ["CS101", "CS102", "IT101"]),

    # ---------------- IT
    ("Mr. Rajesh Kannan", "rajesh@college.edu", "IT", "Associate Professor", 16, ["IT101", "IT102", "IT103"]),
    ("Ms. Swetha Raghavan", "swetha@college.edu", "IT", "Assistant Professor", 18, ["IT101", "IT102", "IT103"]),
]
