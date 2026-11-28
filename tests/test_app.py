"""Integration checks for the Flask application entry point."""
import unittest

from app import app


class ApplicationIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    def test_existing_blueprints_are_registered(self):
        self.assertIn("admin", app.blueprints)
        self.assertIn("timetable", app.blueprints)
        self.assertIn("workload", app.blueprints)

    def test_expected_blueprint_urls_exist(self):
        rules = {rule.rule for rule in app.url_map.iter_rules()}
        self.assertIn("/admin/", rules)
        self.assertIn("/timetable/", rules)
        self.assertIn("/workload/", rules)

    def test_admin_and_workload_pages_render(self):
        self.assertEqual(self.client.get("/").status_code, 302)
        self.assertEqual(self.client.get("/admin/").status_code, 200)
        self.assertEqual(self.client.get("/workload/").status_code, 200)


if __name__ == "__main__":
    unittest.main()
