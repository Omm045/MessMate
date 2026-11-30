"""Run: python -m unittest tests"""
import re
import tempfile
import unittest
from pathlib import Path

from app import app
from database.db import connect
from database.seed import seed
from modules.analytics import detect_problems
from modules.menu import get_menu


class MessMateTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = Path(folder.name) / "test.db"
        seed(path)
        app.config["DATABASE"] = path
        self.db = connect(path)
        self.addCleanup(self.db.close)
        self.client = app.test_client()

    def post(self, url, **data):
        page = self.client.get("/", follow_redirects=True).text
        token = re.search(r'name="csrf" value="(\w+)"', page).group(1)
        return self.client.post(url, data={**data, "csrf": token}, follow_redirects=True).text

    def login(self, who="student1", password="student123"):
        return self.post("/", email=f"{who}@messmate.test", password=password)

    def admin(self):
        self.login("admin", "admin123")

    def rate(self, score, **extra):
        data = dict(meal="lunch", taste=score, quality=score, quantity=score, hygiene=score)
        return self.post("/student/feedback", **{**data, **extra})

    # Phase 1
    def test_login_roles_and_seed_data(self):
        self.assertIn("Wrong email", self.login(password="bad"))
        self.assertIn("Rate a meal", self.login())
        self.assertEqual(self.client.get("/admin").status_code, 403)
        self.post("/logout")
        self.assertIn("Dashboard", self.login("admin", "admin123"))
        self.assertGreater(self.db.execute("SELECT COUNT(*) FROM feedback").fetchone()[0], 100)
        stored = self.db.execute("SELECT password_hash FROM users").fetchone()[0]
        self.assertNotIn("admin123", stored)

    # Phase 2
    def test_admin_adds_tomorrow_menu_and_student_sees_today(self):
        from datetime import date, timedelta
        tomorrow = (date.today() + timedelta(1)).isoformat()
        self.admin()
        self.assertIn("Menu saved", self.post("/admin/menu", date=tomorrow, meal="lunch",
                                              items="Tomorrow Special", action="save"))
        self.assertEqual(get_menu(self.db, tomorrow)["lunch"]["items"], "Tomorrow Special")
        menu_id = get_menu(self.db, tomorrow)["lunch"]["id"]
        self.assertIn("Menu deleted", self.post("/admin/menu", date=tomorrow, meal="lunch",
                                                menu_id=menu_id, action="delete"))
        today = date.today().isoformat()
        used = get_menu(self.db, today)["lunch"]["id"]
        self.assertIn("edit it instead", self.post("/admin/menu", date=today, meal="lunch",
                                                   menu_id=used, action="delete"))
        self.post("/admin/menu", date=today, meal="lunch", items="Edited Lunch",
                  action="save")
        self.post("/logout")
        self.assertIn("Edited Lunch", self.login())

    # Phase 3
    def test_feedback(self):
        self.login()
        for bad in (0, 7, "x"):
            self.assertIn("from 1 to 5", self.rate(bad))
        self.assertIn("Overall rating: 4.0",
                      self.rate(4, taste=3, quantity=5, comment="ok", anonymous="on"))
        row = self.db.execute("SELECT * FROM feedback ORDER BY id DESC").fetchone()
        self.assertEqual((row["overall"], row["comment"], row["is_anonymous"]), (4.0, "ok", 1))
        self.assertIn("already rated", self.rate(5))

    def test_boundary_ratings(self):
        self.login()
        self.assertIn("Overall rating: 1.0", self.rate(1))
        self.assertIn("Overall rating: 5.0", self.rate(5, meal="dinner"))

    # Phase 4
    def test_anonymous_complaint_full_workflow(self):
        self.login()
        self.assertIn("Complaint submitted", self.post(
            "/student/complaint", category="hygiene", description="Unique issue",
            meal="lunch", anonymous="on"))
        self.post("/logout")
        self.admin()
        page = self.client.get("/admin/complaints").text
        newest = page.split('<section class="card">')[1]
        self.assertIn("Unique issue", newest)
        self.assertIn("by Anonymous", newest)
        self.assertNotIn("Student 1", newest)
        number = self.db.execute("SELECT MAX(id) FROM complaints").fetchone()[0]
        current = "Open"
        for new in ["Acknowledged", "In Progress", "Resolved", "Closed"]:
            url = f"/admin/complaints/{number}"
            self.assertIn(f"moved to {new}", self.post(url, current=current))
            self.assertIn("already updated", self.post(url, current=current))
            current = new

    # Phase 5
    def test_bad_lunch_days_trigger_warning_and_dashboard(self):
        alerts = " ".join(detect_problems(self.db))
        self.assertIn("Today's lunch", alerts)
        self.assertIn("Lunch ratings dropped", alerts)
        self.assertIn("Hygiene complaints rose", alerts)
        self.assertNotIn("Breakfast", alerts)
        self.admin()
        page = self.client.get("/admin").text
        self.assertIn("Attention Required", page)
        self.assertEqual(page.count('class="plotly-graph-div"'), 3)
        empty = self.client.get("/admin?start=2000-01-01&end=2000-01-02").text
        self.assertIn("No data", empty)
        response = self.client.get("/admin/export.csv")
        self.assertIn("date,meal_type,overall,comment", response.text)


if __name__ == "__main__":
    unittest.main()
