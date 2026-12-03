# python-project
faculty workload management
project confirmed by Haritha.
project confirmed by asmitaa
project confirmedd by atheetha
project confirmed by bhima

## Run locally...pp

```
python -m venv .venv
.venv\Scripts\activate          (Mac/Linux: source .venv/bin/activate)
pip install -r requirements.txt
python app.py
```

Open http://localhost:5000 and log in with `admin / admin123` or
`priya@college.edu / faculty123`. The database `timetable.db` is created on
the first run (delete it to start again from the fixed data).

The first run also loads the staff from the `faculty_data` folder: 25 faculty
with the subjects they teach, a login for each (their email, password
`faculty123`) and some recorded leave.

First steps as admin:
1. **Timetable Builder** - press **Generate timetable**. Faculty are allocated
   automatically and the whole week is filled with no clashes or warnings.
   Click any cell to change a class (clashes are refused).
2. **Clash Report**, **Workload Summary**, **Staff Leave** and **Timetable Reports**
   now show the real timetable.
3. **Faculty** - add, edit or remove staff and the subjects they can teach.

## Faculty data

| File | Contents |
|---|---|
| `faculty_data/faculty.py` | Staff: name, email (login), department, designation, max hours, subjects |
| `faculty_data/leaves.py` | Recorded leave |
| `faculty_data/loader.py` | Loads them once into a new database |
| `faculty_data/check.py` | Proves the data gives a perfect timetable |

After changing the faculty data, check it:

```
python -m faculty_data.check                (fresh database)
python -m faculty_data.check timetable.db   (a copy of your database)
```

It prints `OK - perfect timetable` when every subject is allocated and there
are no clashes, overloads or empty periods.

## Project layout

| Part | Where |
|---|---|
| Frontend pages (HTML + Bootstrap) | `front/` (served at `/index.html` etc.) |
| JSON API used by the pages | `routes/api/` — endpoint list in [API.md](API.md) |
| Database tables | `db.py`, fixed college data in `seed_data.py` |
| Staff, their subjects, logins, leave | `faculty_data/` |
| Faculty-subject allocation | `allocation.py` |
| Timetable generator | `timetable/` |
| Workload calculations | `routes/workload.py` |
| Older server-rendered pages | `/admin`, `/timetable`, `/workload` |

## Tests

Install the test tools once, then run all tests before merging to `main`:

```
pip install -r requirements-dev.txt
pytest
```

`pytest -v` lists every test by name. Each test uses its own temporary
database, so `timetable.db` is never changed.
