"""Urdu, demo logins and the 3D-office API.  Run: python -m unittest tests.test_office_i18n -v"""
import os, re, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app as dehadiq, i18n


class OfficeTests(unittest.TestCase):
    def setUp(self):
        d = tempfile.mkdtemp()
        self.app = dehadiq.create_app({"TESTING": True, "SECRET_KEY": "k" * 32, "DEMO_ACCOUNTS": True,
                                       "DATABASE": os.path.join(d, "t.db")})

    def login(self, email, pw):
        c = self.app.test_client()
        t = re.search(r'name="csrf_token" value="([^"]+)"', c.get("/login").get_data(as_text=True)).group(1)
        r = c.post("/login", data={"identifier": email, "password": pw, "csrf_token": t})
        return c, r

    def test_demo_logins_work_and_are_repaired(self):
        for e, p in (("worker@dehadiq.pk", "Worker@123"), ("employer@dehadiq.pk", "Employer@123"), ("admin@dehadiq.pk", "Admin@12345")):
            self.assertEqual(self.login(e, p)[1].status_code, 302)
        with self.app.app_context():                       # break one password, restart -> repaired
            import db
            db.get_db().execute("UPDATE users SET password='x' WHERE email='worker@dehadiq.pk'"); db.get_db().commit()
        dehadiq._seed_demo_accounts(self.app)
        self.assertEqual(self.login("worker@dehadiq.pk", "Worker@123")[1].status_code, 302)

    def test_urdu_switch(self):
        c = self.app.test_client(); c.get("/lang/ur")
        html = c.get("/login").get_data(as_text=True)
        self.assertIn('dir="rtl"', html); self.assertIn("لاگ اِن", html)
        c.get("/lang/en"); self.assertIn('dir="ltr"', c.get("/login").get_data(as_text=True))

    def test_language_survives_login(self):
        c = self.app.test_client(); c.get("/lang/ur")
        t = re.search(r'name="csrf_token" value="([^"]+)"', c.get("/login").get_data(as_text=True)).group(1)
        c.post("/login", data={"identifier": "worker@dehadiq.pk", "password": "Worker@123", "csrf_token": t})
        self.assertIn('lang="ur"', c.get("/labor-dashboard").get_data(as_text=True))

    def test_scripts_untouched(self):
        self.assertEqual(i18n.translate_html("<script>if(a>1&&b<2){}</script>"), "<script>if(a>1&&b<2){}</script>")

    def test_api_roles(self):
        anon = self.app.test_client().get("/api/dept/attendance").get_json()
        self.assertFalse(anon["authenticated"]); self.assertEqual(anon["data"], {})
        w, _ = self.login("worker@dehadiq.pk", "Worker@123")
        self.assertEqual(w.get("/api/dept/employers").get_json()["restricted"], "employer")
        self.assertIn("profile", w.get("/api/dept/workers").get_json()["data"])
        e, _ = self.login("employer@dehadiq.pk", "Employer@123")
        self.assertIn("counts", e.get("/api/dept/employers").get_json()["data"])
        self.assertNotIn("top_workers", e.get("/api/dept/insights").get_json()["data"])
        a, _ = self.login("admin@dehadiq.pk", "Admin@12345")
        self.assertIn("top_workers", a.get("/api/dept/insights").get_json()["data"])
        # each person only sees their own payments
        self.assertEqual(len(w.get("/api/dept/payments").get_json()["data"]["records"]), 1)
        self.assertEqual(len(a.get("/api/dept/payments").get_json()["data"]["records"]), 0)


if __name__ == "__main__":
    unittest.main()
