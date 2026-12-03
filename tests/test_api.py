"""Tests for the JSON API used by the front/ pages.

Each test gets a fresh temporary database, so timetable.db is never changed.
"""
import os
import tempfile
import unittest

from app import create_app


class ApiTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        os.environ["TIMETABLE_DB_PATH"] = os.path.join(self.tmp.name, "test.db")
        self.app = create_app()
        self.client = self.app.test_client()

    def tearDown(self):
        os.environ.pop("TIMETABLE_DB_PATH", None)
        self.tmp.cleanup()

    # ------------------------------------------------------------ helpers
    def login(self, username="admin", password="admin123", role="admin"):
        r = self.client.post("/api/login", json={"username": username, "password": password, "role": role})
        self.assertEqual(r.status_code, 200, r.get_json())
        return r.get_json()["data"]

    def data(self, response, status=200):
        self.assertEqual(response.status_code, status, response.get_json())
        return response.get_json()["data"]

    def subject_ids(self, *codes):
        subjects = self.data(self.client.get("/api/subjects"))
        return [s["id"] for s in subjects if s["code"] in codes]



class FacultyDataTests(ApiTestCase):
    def test_faculty_data_is_loaded(self):
        from faculty_data.faculty import FACULTY
        from faculty_data.leaves import LEAVES
        self.login()
        faculty = self.data(self.client.get("/api/faculty"))
        self.assertEqual(len(faculty), len(FACULTY))
        self.assertTrue(all(f["hasLogin"] and f["subjects"] for f in faculty))
        self.assertEqual(len(self.data(self.client.get("/api/leaves"))), len(LEAVES))
        self.login("arun@college.edu", "faculty123", "faculty")

    def test_loaded_only_once(self):
        """A faculty the admin deletes must not come back when the app restarts."""
        self.login()
        arun = self.data(self.client.get("/api/faculty?search=arun"))[0]
        self.data(self.client.delete(f"/api/faculty/{arun['id']}"))
        create_app()
        self.assertEqual(self.data(self.client.get("/api/faculty?search=arun")), [])


class AuthTests(ApiTestCase):
    def test_api_needs_login(self):
        r = self.client.get("/api/faculty")
        self.assertEqual(r.status_code, 401)
        self.assertFalse(r.get_json()["ok"])

    def test_demo_logins(self):
        admin = self.login()
        self.assertEqual(admin["role"], "admin")
        priya = self.login("priya@college.edu", "faculty123", "faculty")
        self.assertEqual(priya["name"], "Ms. Priya Venkatesh")
        self.assertIsNotNone(priya["facultyId"])
        self.assertEqual(self.data(self.client.get("/api/me"))["username"], "priya@college.edu")

    def test_wrong_password_or_role(self):
        r = self.client.post("/api/login", json={"username": "admin", "password": "nope"})
        self.assertEqual(r.status_code, 401)
        r = self.client.post("/api/login", json={"username": "admin", "password": "admin123", "role": "faculty"})
        self.assertEqual(r.status_code, 401)

    def test_faculty_cannot_change_master_data(self):
        self.login("priya@college.edu", "faculty123", "faculty")
        r = self.client.post("/api/rooms", json={"name": "X-1"})
        self.assertEqual(r.status_code, 403)

    def test_front_pages_are_served(self):
        self.assertEqual(self.client.get("/").status_code, 302)
        r = self.client.get("/index.html")
        self.assertEqual(r.status_code, 200)
        r.close()
        r = self.client.get("/js/app.js")
        self.assertEqual(r.status_code, 200)
        r.close()


class MasterDataTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.login()

    def test_faculty_crud_with_front_field_names(self):
        ids = self.subject_ids("CS101", "CS102")
        f = self.data(self.client.post("/api/faculty", json={
            "name": "Mr. Test Tutor", "email": "tutor@college.edu", "department": "Maths",
            "designation": "Assistant Professor", "maxHours": "16", "subjectIds": ids}), 201)
        self.assertEqual(f["department"], "Science & Humanities")
        self.assertEqual(f["subjectIds"], sorted(ids))
        self.assertTrue(f["code"].startswith("F"))

        f = self.data(self.client.put(f"/api/faculty/{f['id']}", json={"maxHours": 12}))
        self.assertEqual(f["maxHours"], 12)
        self.assertEqual(f["email"], "tutor@college.edu")       # unchanged fields are kept

        found = self.data(self.client.get("/api/faculty?search=tutor"))
        self.assertEqual([x["name"] for x in found], ["Mr. Test Tutor"])

        self.data(self.client.delete(f"/api/faculty/{f['id']}"))
        self.assertEqual(self.client.get(f"/api/faculty/{f['id']}").status_code, 404)

    def test_faculty_password_creates_login(self):
        f = self.data(self.client.post("/api/faculty", json={
            "name": "Ms. Test Two", "email": "two@college.edu", "department": "English",
            "password": "secret12"}), 201)
        self.assertTrue(f["hasLogin"])
        r = self.client.post("/api/faculty", json={"name": "X", "department": "CSE", "password": "secret12"})
        self.assertEqual(r.status_code, 400)          # a login needs an email
        two = self.login("two@college.edu", "secret12", "faculty")
        self.assertEqual(two["facultyId"], f["id"])

    def test_faculty_validation(self):
        r = self.client.post("/api/faculty", json={"name": "", "department": "CSE"})
        self.assertEqual(r.status_code, 400)
        r = self.client.post("/api/faculty", json={"name": "A", "department": "CSE", "maxHours": 99})
        self.assertEqual(r.status_code, 400)
        r = self.client.post("/api/faculty", json={"name": "A", "department": "CSE",
                                                   "email": "priya@college.edu"})
        self.assertEqual(r.status_code, 409)

    def test_subject_type_and_hours(self):
        s = self.data(self.client.post("/api/subjects", json={
            "code": "cs999", "name": "Python Lab", "type": "Lab", "hoursPerWeek": 2, "department": "CSE"}), 201)
        self.assertEqual((s["code"], s["type"], s["labPeriods"], s["labType"]), ("CS999", "Lab", 2, "CLASSROOM"))
        s = self.data(self.client.put(f"/api/subjects/{s['id']}", json={"type": "Theory", "hoursPerWeek": 4}))
        self.assertEqual((s["theoryPeriods"], s["labPeriods"], s["labType"]), (4, 0, "NONE"))
        r = self.client.post("/api/subjects", json={"code": "CS999", "name": "x", "hoursPerWeek": 1,
                                                    "department": "CSE"})
        self.assertEqual(r.status_code, 409)
        self.data(self.client.delete(f"/api/subjects/{s['id']}"))

    def test_subject_used_by_section_cannot_be_deleted(self):
        (sid,) = self.subject_ids("MA101")
        self.assertEqual(self.client.delete(f"/api/subjects/{sid}").status_code, 409)

    def test_rooms_crud(self):
        room = self.data(self.client.post("/api/rooms", json={
            "name": "A-301", "type": "Classroom", "capacity": 70, "building": "Block A"}), 201)
        self.assertEqual((room["capacity"], room["building"]), (70, "Block A"))
        r = self.client.post("/api/rooms", json={"name": "a-301"})
        self.assertEqual(r.status_code, 409)
        self.data(self.client.delete(f"/api/rooms/{room['id']}"))

    def test_home_room_cannot_be_deleted(self):
        section = self.data(self.client.get("/api/sections"))[0]
        r = self.client.delete(f"/api/rooms/{section['homeRoomId']}")
        self.assertEqual(r.status_code, 409)

    def test_sections_crud_gets_home_room_and_subjects(self):
        self.data(self.client.post("/api/rooms", json={"name": "301", "type": "Classroom"}), 201)
        sec = self.data(self.client.post("/api/sections", json={
            "name": "CSE-C", "department": "CSE", "year": 1, "strength": 55}), 201)
        self.assertEqual(sec["homeRoom"], "301")
        self.assertEqual(len(sec["subjectIds"]), 7)        # the usual CSE subjects
        sec = self.data(self.client.put(f"/api/sections/{sec['id']}", json={"strength": 58}))
        self.assertEqual((sec["strength"], sec["homeRoom"]), (58, "301"))
        self.data(self.client.delete(f"/api/sections/{sec['id']}"))


class TimetableTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.login()

    def first_class(self):
        sections = self.data(self.client.get("/api/sections"))
        a, b = sections[0], sections[1]
        (subject_id,) = self.subject_ids("MA102")
        return a, b, subject_id

    def test_manual_slot_and_clash_checks(self):
        a, b, subject_id = self.first_class()
        priya = self.data(self.client.get("/api/faculty?search=priya"))[0]
        slot = self.data(self.client.post("/api/timetable", json={
            "sectionId": a["id"], "day": "Mon", "period": 1, "subjectId": subject_id,
            "facultyId": priya["id"], "roomId": a["homeRoomId"]}), 201)
        self.assertEqual((slot["day"], slot["period"], slot["slotType"]), ("Monday", 1, "Theory"))

        # same faculty, other section, same time -> faculty clash
        r = self.client.post("/api/timetable", json={
            "sectionId": b["id"], "day": "Monday", "period": 1, "subjectId": subject_id,
            "facultyId": priya["id"], "roomId": b["homeRoomId"]})
        self.assertEqual(r.status_code, 409)
        self.assertIn("Faculty clash", r.get_json()["message"])

        # Monday has no period 6
        r = self.client.post("/api/timetable", json={
            "sectionId": a["id"], "day": "Monday", "period": 6, "subjectId": subject_id,
            "facultyId": priya["id"], "roomId": a["homeRoomId"]})
        self.assertEqual(r.status_code, 400)

        view = self.data(self.client.get(f"/api/timetable?section={a['name']}"))
        self.assertEqual(len(view["slots"]), 1)
        self.assertEqual(len(view["periods"]), 7)
        self.assertTrue(any(h["assigned"] == 1 for h in view["subjectHours"]))

        self.data(self.client.delete(f"/api/timetable/{slot['id']}"))
        self.assertEqual(self.data(self.client.get("/api/timetable"))["slots"], [])

    def test_generate_with_faculty_data_is_perfect(self):
        """The faculty_data folder must give a timetable with nothing to report."""
        r = self.client.post("/api/timetable/generate")
        body = r.get_json()
        self.assertEqual(r.status_code, 200, body)
        self.assertNotIn("warnings", body)
        result = body["data"]
        self.assertEqual(result["unallocated"], [])
        self.assertEqual(result["problems"], [])
        self.assertEqual(result["allocated"], 78)
        clashes = self.data(self.client.get("/api/clashes"))
        self.assertEqual(clashes["clashes"], [])
        self.assertEqual(clashes["warnings"], [])

    def test_generate_full_timetable_then_reports(self):
        result = self.data(self.client.post("/api/timetable/generate"))
        self.assertEqual(result["unallocated"], [])
        self.assertGreater(result["savedPeriods"], 0)

        clashes = self.data(self.client.get("/api/clashes"))
        self.assertEqual(clashes["clashes"], [])

        workload = self.data(self.client.get("/api/workload"))["faculty"]
        busy = [w for w in workload if w["total"]]
        self.assertTrue(busy)
        self.assertTrue(all(w["theory"] + w["lab"] == w["total"] for w in workload))
        self.assertTrue(any(w["lab"] for w in workload))

        dashboard = self.data(self.client.get("/api/dashboard?day=Tuesday"))
        self.assertEqual(dashboard["today"]["day"], "Tuesday")
        self.assertGreater(dashboard["counts"]["classesPerWeek"], 0)

        report = self.data(self.client.get("/api/reports?type=sections"))
        self.assertEqual(len(report["timetables"]), 10)

        for url in ("/api/timetable/csv?section=CSE-A", "/api/workload/csv", "/api/reports/csv?type=faculty"):
            r = self.client.get(url)
            self.assertEqual(r.status_code, 200, url)
            self.assertEqual(r.mimetype, "text/csv")
            self.assertIn("attachment", r.headers["Content-Disposition"])

    def test_settings_are_read_only(self):
        settings = self.data(self.client.get("/api/settings"))
        self.assertEqual(settings["periods"][4], {"no": 5, "start": "12:50", "end": "13:40", "label": "P5"})
        self.assertEqual(self.client.put("/api/settings", json={}).status_code, 501)


class LeaveTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.login()
        self.data(self.client.post("/api/timetable/generate"))
        self.seeded_leaves = len(self.data(self.client.get("/api/leaves")))

    def busy_teacher_and_date(self):
        # 2026-12-01 is a Tuesday
        for w in self.data(self.client.get("/api/workload"))["faculty"]:
            plan = self.data(self.client.get(f"/api/substitutes?facultyId={w['facultyId']}&date=2026-12-01"))
            if plan["classes"]:
                return w["facultyId"], plan
        self.fail("nobody teaches on Tuesday")

    def test_substitutes_and_leave(self):
        faculty_id, plan = self.busy_teacher_and_date()
        self.assertEqual(plan["day"], "Tuesday")
        first = plan["classes"][0]
        self.assertTrue(first["candidates"])
        self.assertNotIn(faculty_id, [c["id"] for c in first["candidates"]])

        choice = [{"timetableId": first["timetableId"], "substituteId": first["candidates"][0]["id"]}]
        leave = self.data(self.client.post("/api/leaves", json={
            "facultyId": faculty_id, "date": "2026-12-01", "reason": "Sick leave",
            "substitutes": choice}), 201)
        self.assertEqual(leave["substitutes"][0]["substituteId"], choice[0]["substituteId"])

        # same faculty, same date again -> 409
        r = self.client.post("/api/leaves", json={"facultyId": faculty_id, "date": "2026-12-01",
                                                  "reason": "Sick leave"})
        self.assertEqual(r.status_code, 409)

        self.assertEqual(len(self.data(self.client.get("/api/leaves"))), self.seeded_leaves + 1)
        self.data(self.client.delete(f"/api/leaves/{leave['id']}"))
        self.assertEqual(len(self.data(self.client.get("/api/leaves"))), self.seeded_leaves)

    def test_week_view_shows_leave_and_cover(self):
        absent, plan = self.busy_teacher_and_date()
        first = plan["classes"][0]
        substitute = first["candidates"][0]["id"]
        self.data(self.client.post("/api/leaves", json={
            "facultyId": absent, "date": "2026-12-01", "reason": "Sick leave",
            "substitutes": [{"timetableId": first["timetableId"], "substituteId": substitute}]}), 201)

        # the absent teacher's Tuesday classes in that week
        view = self.data(self.client.get(f"/api/timetable?faculty={absent}&week=2026-12-03"))
        self.assertEqual(view["week"]["start"], "2026-11-30")
        tuesday = [s for s in view["slots"] if s["day"] == "Tuesday"]
        self.assertTrue(all(s["onLeave"] and s["date"] == "2026-12-01" for s in tuesday))
        covered = [s for s in tuesday if s["substituteId"]]
        self.assertEqual([s["substituteId"] for s in covered], [substitute])

        # the substitute sees the extra class
        sub_view = self.data(self.client.get(f"/api/timetable?faculty={substitute}&week=2026-12-01"))
        extra = [s for s in sub_view["slots"] if s.get("isCover")]
        self.assertEqual(len(extra), 1)
        self.assertEqual((extra[0]["day"], extra[0]["period"]), ("Tuesday", first["period"]))

        # the next week and the plain pattern are not affected
        later = self.data(self.client.get(f"/api/timetable?faculty={absent}&week=2026-12-08"))
        self.assertFalse(any(s["onLeave"] for s in later["slots"]))
        pattern = self.data(self.client.get(f"/api/timetable?faculty={absent}"))
        self.assertIsNone(pattern["week"])
        self.assertNotIn("onLeave", pattern["slots"][0])

    def test_arrange_cover_later_and_keep_it_after_generate(self):
        absent, plan = self.busy_teacher_and_date()
        leave = self.data(self.client.post("/api/leaves", json={
            "facultyId": absent, "date": "2026-12-01", "reason": "Casual leave"}), 201)
        self.assertEqual(leave["covered"], 0)
        self.assertEqual(leave["uncovered"], len(plan["classes"]))

        cover = self.data(self.client.get(f"/api/leaves/{leave['id']}/cover"))
        choice = [{"timetableId": c["timetableId"], "substituteId": c["candidates"][0]["id"]}
                  for c in cover["classes"] if c["candidates"]]
        saved = self.data(self.client.put(f"/api/leaves/{leave['id']}/cover", json={"substitutes": choice}))
        self.assertEqual(saved["covered"], len(choice))

        # timetable ids change when it is generated again; the cover must stay
        self.data(self.client.post("/api/timetable/generate"))
        again = self.data(self.client.get(f"/api/leaves/{leave['id']}/cover"))
        self.assertEqual(sum(1 for c in again["classes"] if c["substituteId"]), len(choice))

        # a faculty user cannot arrange cover
        self.login("priya@college.edu", "faculty123", "faculty")
        r = self.client.put(f"/api/leaves/{leave['id']}/cover", json={"substitutes": []})
        self.assertEqual(r.status_code, 403)

    def test_dashboard_counts_cover_needed_this_week(self):
        from routes.api.week import week_of
        week = week_of()
        for w in self.data(self.client.get("/api/workload"))["faculty"]:
            plan = self.data(self.client.get(f"/api/substitutes?facultyId={w['facultyId']}&date={week['start']}"))
            if plan["classes"] and not plan["leaveId"]:
                break
        self.data(self.client.post("/api/leaves", json={
            "facultyId": w["facultyId"], "date": week["start"], "reason": "Sick leave"}), 201)
        dashboard = self.data(self.client.get("/api/dashboard"))
        self.assertGreaterEqual(dashboard["counts"]["coverNeeded"], len(plan["classes"]))
        self.assertTrue(all(s["onLeave"] for s in dashboard["coverNeeded"]))

    def test_faculty_applies_own_leave_only(self):
        priya = self.login("priya@college.edu", "faculty123", "faculty")
        leave = self.data(self.client.post("/api/leaves", json={
            "facultyId": 999, "date": "2026-12-02", "reason": "Casual leave"}), 201)
        self.assertEqual(leave["facultyId"], priya["facultyId"])
        mine = self.data(self.client.get(f"/api/workload/{priya['facultyId']}"))
        self.assertIn("freePeriods", mine)
        other = priya["facultyId"] + 1
        self.assertEqual(self.client.get(f"/api/workload/{other}").status_code, 403)


if __name__ == "__main__":
    unittest.main()
