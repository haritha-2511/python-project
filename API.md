# API for the front/ pages

All URLs start with `/api`. The pages are served by the same Flask app
(`http://localhost:5000/index.html`), so `fetch("/api/...")` works without any
CORS setup. Send JSON bodies with `Content-Type: application/json`.

Every answer has the same shape:

```json
{ "ok": true,  "data": { ... }, "warnings": ["optional messages"] }
{ "ok": false, "message": "What went wrong, ready to show to the user" }
```

| Status | Meaning |
|---|---|
| 200 / 201 | done (201 = created) |
| 400 | a form value is wrong (`message` says which) |
| 401 | not logged in, go to `index.html` |
| 403 | logged in, but not allowed (e.g. faculty trying to edit master data) |
| 404 | not found |
| 409 | conflict: clash, duplicate, or still in use |
| 501 | not available yet (saving time slots) |

Login uses a session cookie. `fetch` sends it automatically for same-site requests.
A **faculty** user can read everything they need, and can only add/delete their own leave.

---

## Login — index.html

| Method + URL | Body | Returns |
|---|---|---|
| `POST /api/login` | `{username, password, role}` (`role` = `admin` / `faculty`) | `{id, username, role, facultyId, name}` |
| `POST /api/logout` | – | – |
| `GET /api/me` | – | the logged-in user (same shape as login) |

Demo: `admin / admin123`, `priya@college.edu / faculty123`.

## Dropdown values

`GET /api/options` → `{departments, designations, roomTypes, labTypes:[{value,label}], leaveReasons, days}`

Department names `Maths` and `English` from the current dropdowns are accepted and stored as `Science & Humanities`.

## Admin dashboard — admin-dashboard.html

`GET /api/dashboard[?day=Tuesday]` →
```
counts:   {faculty, subjects, sections, rooms, classesPerWeek, clashes, warnings, leavesToday}
clashes:  [ clash ]                      (see Clash report)
workload: [ workload row ]               (see Workload)
today:    {day, classes: [ slot ]}       (today, or Monday at the weekend)
```

## Master data — manage-*.html

Same pattern for all four: `GET /api/<name>?search=text`, `GET /api/<name>/<id>`,
`POST /api/<name>`, `PUT /api/<name>/<id>`, `DELETE /api/<name>/<id>`.
`PUT` only changes the fields you send.

| Resource | Send (form `name=`) | Also returned |
|---|---|---|
| `faculty` | `name`*, `email`, `department`*, `designation`, `maxHours` (1–35, default 16), `subjectIds` (list of subject ids) | `id, code, subjects (codes), allocatedHours, scheduledHours` |
| `subjects` | `code`*, `name`*, `department`*, `type` (`Theory`/`Lab`) + `hoursPerWeek` (1–10). For a subject with both, send `theoryPeriods` + `labPeriods` (+ `labType`) instead. | `id, type (Theory / Lab / Theory + Lab), theoryPeriods, labPeriods, labType, sectionCount, facultyCount` |
| `rooms` | `name`*, `type` (`Classroom`/`Lab`), `capacity`, `building`, `labUses` (e.g. `["COMPUTER"]`, labs only) | `id` |
| `sections` | `name`*, `department`*, `year` (1–4), `strength`, `homeRoomId` (optional, a free classroom is picked), `subjectIds` (optional, the department's usual subjects are used) | `id, homeRoom, subjects (codes), theoryPeriods, labPeriods` |

\* required

Delete rules: a subject studied by a section, a room that is a section's classroom, or a
room used in the timetable cannot be deleted (409). Deleting faculty or a section also
removes their timetable periods.

## Timetable — timetable.html, reports.html, faculty-dashboard.html

**Slot** (one period in the timetable):
```
{id, day, period, timing, slotType (Theory / Lab / Library), sectionId, section,
 subjectId, subjectCode, subjectName, facultyId, faculty, roomId, room, clash (true/false)}
```

| Method + URL | Body / query | Returns |
|---|---|---|
| `GET /api/timetable` | `?section=` or `?faculty=` or `?room=` (id or name). None = whole college. Add `&week=YYYY-MM-DD` (any day of the week) to see that real week with leave and cover. | `{view, id, name, days, periods:[{no,start,end,label}], dayPeriods, breaks, labPairs, week, slots:[slot], subjectHours*}` |
| `POST /api/timetable` | `{sectionId, day, period, subjectId, facultyId, roomId, slotType?}`. With `id` in the body it edits that slot. | the saved slot + `warnings`, or **409** `"Faculty clash: … already teaches CSE-B on Monday P2."` |
| `PUT /api/timetable/<id>` | any of the fields above | the saved slot |
| `DELETE /api/timetable/<id>` | – | – |
| `POST /api/timetable/generate` | – | `{allocated, unallocated:[{section, code, subject, reason}], savedPeriods, problems:[text]}` |
| `GET /api/allocation` | – | which faculty teaches which subject to which section |

\* `subjectHours` (only with `?section=`): `[{subjectId, subjectCode, subjectName, assigned, required}]`

**Weekly pattern vs a real week.** The timetable is a weekly pattern; leave is for one date.
Without `week`, `week` is `null` and slots are the plain pattern. With `week`:
- `week` = `{start, end, dates: {"Monday": "2026-11-30", ...}}` (at the weekend: the next week)
- every slot gets `date` and `onLeave`. When the teacher is on leave that date it also gets
  `leaveId, leaveReason, substituteId, substitute` (`substituteId` is `null` = needs cover)
- in a `?faculty=` view, the classes that faculty covers that week are added with
  `isCover: true, coverFor` (the absent teacher), `id: null`, `patternId` (the original period)

`day` may be `Mon` or `Monday`. Monday and Wednesday only have periods 1–5.
**Generate replaces the whole saved timetable, including manual changes.** Ask the user to confirm first.

## Clash report — clashes.html

`GET /api/clashes` → `{clashes, warnings, clashCount, warningCount}`
- clash: `{type (Faculty clash / Room clash / Section clash), day, period, details, slotIds, kind (faculty / room / section), id, name}`
- warning: `{type, details}` — room too small, lab not in a lab, faculty overloaded, subject short of periods

## Workload — workload.html, faculty-dashboard.html

| Method + URL | Returns |
|---|---|
| `GET /api/workload[?department=CSE]` | `{faculty:[row], summary:{Overloaded, Optimal, Underloaded}}` |
| `GET /api/workload/<facultyId>` | row + `subjectWise:[{subjectCode, subjectName, section, hours, labHours}]`, `freePeriods` (per day), `freeHours` |

Row: `{facultyId, code, name, department, theory, lab, total, max, utilisation (%), status, teachingMinutes}`.
One period = one hour. Status: **Overloaded** (total > max), **Underloaded** (total < 60% of max), else **Optimal**.
A faculty user can only open their own `/api/workload/<facultyId>`.

## Staff leave — leave.html, faculty-dashboard.html

| Method + URL | Body / query | Returns |
|---|---|---|
| `GET /api/substitutes` | `?facultyId=3&date=2026-12-01` | `{faculty, date, day, leaveId, classes:[class]}` (`leaveId` is set if leave is already saved that day) |
| `GET /api/leaves` | `?facultyId=`, `?date=`, `?from=`, `?to=` (faculty users always get only their own) | `[leave]` |
| `POST /api/leaves` | `{facultyId, date, reason, substitutes?:[{timetableId or (sectionId + period), substituteId}]}` | the saved leave (+ warning for classes with no substitute) |
| `GET /api/leaves/<id>/cover` | – | `{leave, classes:[class]}` |
| `PUT /api/leaves/<id>/cover` | `{substitutes:[{timetableId or (sectionId + period), substituteId}]}` (admin; replaces the cover) | the leave |
| `DELETE /api/leaves/<id>` | – | – (its cover is removed too) |

- leave: `{id, facultyId, faculty, date, day, reason, classes, covered, uncovered, substitutes:[{period, section, sectionId, subjectCode, substituteId, substitute}], createdAt}`
- class: `{timetableId, period, timing, subjectId, subjectCode, subjectName, sectionId, section, room, substituteId, candidates:[{id, name, department, load, max, coverThisWeek, canTeach}]}`

Cover is saved by date + period + section (table `substitutions`), not by timetable id, so it
still points to the right class after the timetable is generated again.
Candidates are free in that period, not on leave that date and not already covering another
class then. Cover does not count towards the weekly workload, so faculty at their maximum can
still cover. Ones who can teach the subject come first, then those with the least cover that week.
A faculty user's `facultyId` is ignored: they always apply for themselves, and the admin arranges cover.

The dashboard also returns `coverNeeded` (this week's classes with a teacher on leave and no cover)
and `counts.coverNeeded`; `GET /api/workload/<id>` returns `coverThisWeek`.

## Time slots — settings.html

`GET /api/settings` → `{days, periods:[{no, start, end, label}], dayPeriods, breaks:[{afterPeriod, label}], labPairs}`
`PUT /api/settings` → 501 for now (slots are set in `timetable/slots.py`).

## CSV downloads

Open these as normal links (`window.location = url`), the browser downloads the file:
- `GET /api/timetable/csv?section=CSE-A` (or `faculty=` / `room=`)
- `GET /api/workload/csv[?department=CSE]`
- `GET /api/reports/csv?type=sections|faculty|rooms`

`GET /api/reports?type=sections|faculty|rooms` → `{type, timetables:[{id, name, slots:[slot]}]}` for the print page.
