"""Auth tests: registration, roles, login, copy/paste passwords.
Run:  python -m unittest tests.test_auth -v
"""
import os, re, sqlite3, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from werkzeug.security import generate_password_hash
import app as dehadiq
import db

ADMIN_CODE = "owner-secret-123"
_counter = [0]

def token(client, path):
    html = client.get(path).get_data(as_text=True)
    return re.search(r'name="csrf_token" value="([^"]+)"', html).group(1)

def new_person(role, password="Secret#Pass1"):
    _counter[0] += 1
    n = _counter[0]
    data = dict(name=f"Test User {n}", email=f"user{n}@example.com", cnic=f"35202{n:07d}1",
                phone=f"0300{n:07d}", password=password, role=role, area="Lahore",
                latitude="31.5", longitude="74.3")
    if role == "labor":
        data.update(skill="Mason", experience_years="2")
    if role == "admin":
        data["admin_code"] = ADMIN_CODE
    return data

class AuthTests(unittest.TestCase):
    def setUp(self):
        os.environ["ADMIN_REGISTRATION_CODE"] = ADMIN_CODE
        self.dir = tempfile.mkdtemp()
        self.app = dehadiq.create_app({"TESTING": True, "SECRET_KEY": "k" * 32,
                                       "DATABASE": os.path.join(self.dir, "t.db")})

    def register(self, person, verify=True):
        c = self.app.test_client()
        r = c.post("/register", data=dict(person, csrf_token=token(c, "/register")))
        if verify and r.status_code == 302:
            with self.app.app_context():
                db.get_db().execute("UPDATE users SET phone_verified=1 WHERE email=?", (person["email"],))
                db.get_db().commit()
        return r

    def login(self, ident, pw, client=None):
        c = client or self.app.test_client()
        r = c.post("/login", data=dict(identifier=ident, password=pw, csrf_token=token(c, "/login")))
        return r, c

    # ---- registration page ----
    def test_register_page_shows_only_three_roles(self):
        html = self.app.test_client().get("/register").get_data(as_text=True)
        opts = re.findall(r'<option value="(\w*)"[^>]*>([^<]*)</option>', html.split('id="role"')[1].split("</select>")[0])
        self.assertEqual([(v, t.strip()) for v, t in opts if v],
                         [("labor", "Labor"), ("admin", "Admin"), ("employee", "Employee")])
        self.assertNotIn("Employer", html.split('id="role"')[1].split("</select>")[0])

    # ---- roles and dashboards ----
    def test_labor_and_employee_register_login_dashboard(self):
        for role, dash in (("labor", "/labor-dashboard"), ("employee", "/employee-dashboard")):
            p = new_person(role)
            self.assertEqual(self.register(p).status_code, 302)
            r, c = self.login(p["email"], p["password"])
            self.assertEqual((r.status_code, r.headers["Location"]), (302, dash))
            self.assertEqual(c.get(dash).status_code, 200)

    def test_admin_needs_code_and_gets_admin_dashboard(self):
        p = new_person("admin"); p["admin_code"] = "wrong"
        r = self.register(p, verify=False)
        self.assertEqual(r.status_code, 400)
        self.assertIn("authorization code is incorrect", r.get_data(as_text=True))
        p = new_person("admin"); p.pop("admin_code")
        self.assertEqual(self.register(p, verify=False).status_code, 400)
        p = new_person("admin")
        self.assertEqual(self.register(p).status_code, 302)
        r, c = self.login(p["email"], p["password"])
        self.assertEqual(r.headers["Location"], "/admin-dashboard")
        with self.app.app_context():
            row = db.get_db().execute("SELECT role FROM users WHERE email=?", (p["email"],)).fetchone()
            self.assertEqual(row["role"], "admin")

    def test_admin_registration_disabled_without_server_code(self):
        del os.environ["ADMIN_REGISTRATION_CODE"]
        r = self.register(new_person("admin"), verify=False)
        self.assertEqual(r.status_code, 400)
        self.assertIn("disabled", r.get_data(as_text=True))

    def test_invalid_and_old_role_values_rejected(self):
        for bad in ("employer", "Employees", "superuser", ""):
            p = new_person("labor"); p["role"] = bad
            self.assertEqual(self.register(p, verify=False).status_code, 400, bad)

    def test_role_cannot_open_other_dashboards(self):
        p = new_person("labor"); self.register(p)
        _, c = self.login(p["email"], p["password"])
        for url in ("/admin-dashboard", "/employee-dashboard"):
            self.assertEqual(c.get(url).status_code, 302)
            self.assertEqual(c.get(url).headers["Location"], "/labor-dashboard")
        q = new_person("employee"); self.register(q)
        _, c2 = self.login(q["email"], q["password"])
        self.assertEqual(c2.get("/labor-dashboard").headers["Location"], "/employee-dashboard")
        self.assertEqual(self.app.test_client().get("/admin-dashboard").headers["Location"], "/login")

    # ---- passwords ----
    def test_password_is_hashed_not_plain(self):
        p = new_person("labor"); self.register(p)
        with self.app.app_context():
            stored = db.get_db().execute("SELECT password FROM users WHERE email=?", (p["email"],)).fetchone()[0]
        self.assertNotIn(p["password"], stored); self.assertTrue(stored.startswith(("scrypt:", "pbkdf2:")))

    def test_repeated_login_logout(self):
        p = new_person("labor"); self.register(p)
        for _ in range(5):
            r, c = self.login(p["email"], p["password"])
            self.assertEqual(r.status_code, 302)
            self.assertEqual(c.get("/logout").status_code, 302)
            self.assertEqual(c.get("/labor-dashboard").headers["Location"], "/login")

    def test_wrong_password_clear_error(self):
        p = new_person("labor"); self.register(p)
        r, _ = self.login(p["email"], "totally-wrong")
        self.assertEqual(r.status_code, 401)
        self.assertIn("Incorrect email / phone number or password", r.get_data(as_text=True))

    def test_copy_paste_artifacts_still_log_in(self):
        p = new_person("labor", "Secret#Pass1"); self.register(p)
        for pasted in ("Secret#Pass1 ", "Secret#Pass1\n", "Secret#Pass1\r\n", " Secret#Pass1",
                       "Secret#Pass1\u00a0", "Secret#Pass1\u200b", "\ufeffSecret#Pass1"):
            r, _ = self.login(p["email"], pasted)
            self.assertEqual(r.status_code, 302, repr(pasted))
        for wrong in ("secret#pass1", "Secret#Pass", "Secret#Pass12"):
            self.assertEqual(self.login(p["email"], wrong)[0].status_code, 401, wrong)

    def test_identifier_variants(self):
        p = new_person("labor"); self.register(p)
        phone = p["phone"]
        for ident in (p["email"].upper(), f" {p['email']} ", p["email"] + "\u200b", phone,
                      "+92 " + phone[1:4] + " " + phone[4:], phone[:4] + "-" + phone[4:]):
            self.assertEqual(self.login(ident, p["password"])[0].status_code, 302, repr(ident))

    def test_registration_rejects_edge_whitespace_password(self):
        for bad in (" Secret#Pass1", "Secret#Pass1 ", "Secret#Pass1\n", "Secret#Pass1\u200b"):
            r = self.register(new_person("labor", bad), verify=False)
            self.assertEqual(r.status_code, 400, repr(bad))
            self.assertIn("cannot start or end", r.get_data(as_text=True))
        self.assertEqual(self.register(new_person("labor", "Inner space ok 1")).status_code, 302)

    def test_legacy_password_with_trailing_space_still_works_when_typed_exactly(self):
        p = new_person("labor"); self.register(p)
        with self.app.app_context():
            db.get_db().execute("UPDATE users SET password=? WHERE email=?",
                                (generate_password_hash("Legacy pass "), p["email"])); db.get_db().commit()
        self.assertEqual(self.login(p["email"], "Legacy pass ")[0].status_code, 302)  # exact text

    def test_unverified_user_is_sent_to_phone_verification(self):
        p = new_person("labor"); self.register(p, verify=False)
        r, _ = self.login(p["email"], p["password"])
        self.assertEqual(r.headers["Location"], "/verify-phone")

if __name__ == "__main__":
    unittest.main()
