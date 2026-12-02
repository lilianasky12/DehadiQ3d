"""DehadiQ - Daily Wage Work Platform (Flask version).

Run:   python app.py        then open  http://127.0.0.1:5000
"""

import hashlib
import hmac
import math
import os
import re
import secrets
import sqlite3
import time
import unicodedata
from functools import wraps
from pathlib import Path
from urllib.parse import urlparse
from werkzeug.utils import secure_filename

from flask import (Flask, current_app, flash, g, jsonify, redirect,
                   render_template, request, session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash

import db
import i18n
from validators import (EMAIL_RE, mask_cnic, mask_phone, normalize_cnic,
                        normalize_phone)

SKILLS = ["General Labor", "Mason", "Electrician", "Plumber", "Painter", "Carpenter", "Welder", "AC Technician", "Cleaner"]

# Clearly fictional examples used only to preview the frontend. They are not
# registered DehadiQ users and are not stored in the database.
DEMO_WORKERS = [
    {"id": 1, "name": "Demo Worker 01", "skill": "Electrician", "experience_years": 5, "area": "Gulberg, Lahore", "availability": "Available", "summary": "Electrical installation, wiring and repair work."},
    {"id": 2, "name": "Demo Worker 02", "skill": "Plumber", "experience_years": 3, "area": "Shalimar, Lahore", "availability": "Available", "summary": "Water supply lines, pipe fitting and leakage repair."},
    {"id": 3, "name": "Demo Worker 03", "skill": "Painter", "experience_years": 4, "area": "Johar Town, Lahore", "availability": "Available", "summary": "Interior and exterior painting and wall finishing."},
    {"id": 4, "name": "Demo Worker 04", "skill": "Carpenter", "experience_years": 6, "area": "Mughalpura, Lahore", "availability": "Available", "summary": "Door, furniture, cabinet and wood repair work."},
    {"id": 5, "name": "Demo Worker 05", "skill": "Mason", "experience_years": 7, "area": "Shahdara, Lahore", "availability": "Available", "summary": "Brickwork, plaster, tile setting and construction."},
    {"id": 6, "name": "Demo Worker 06", "skill": "Cleaner", "experience_years": 2, "area": "Model Town, Lahore", "availability": "Available", "summary": "Residential and construction-site cleaning."},
    {"id": 7, "name": "Demo Worker 07", "skill": "Welder", "experience_years": 4, "area": "Dharampura, Lahore", "availability": "Available", "summary": "Metal fabrication, gates and welding repair."},
    {"id": 8, "name": "Demo Worker 08", "skill": "AC Technician", "experience_years": 5, "area": "Faisal Town, Lahore", "availability": "Available", "summary": "Air-conditioner installation, maintenance and repair."},
]

# Illustrative jobs for the frontend preview only. No application is stored.
DEMO_JOBS = [
    {"id": 1, "title": "Wall Repair", "category": "Mason", "area": "Shalimar Garden, Lahore", "description": "Repair damaged front-wall plaster and finish the surface.", "workers": 1, "duration": "1 day", "budget": "Discuss with employer"},
    {"id": 2, "title": "House Wiring Work", "category": "Electrician", "area": "Gulberg, Lahore", "description": "Electrical wiring inspection and minor repair work.", "workers": 2, "duration": "2 days", "budget": "Discuss with employer"},
    {"id": 3, "title": "Water Pipe Repair", "category": "Plumber", "area": "Shalimar, Lahore", "description": "Fix a leaking pipe and check the water connection.", "workers": 1, "duration": "Half day", "budget": "Discuss with employer"},
    {"id": 4, "title": "Room Painting", "category": "Painter", "area": "Johar Town, Lahore", "description": "Prepare and paint two interior room walls.", "workers": 2, "duration": "2 days", "budget": "Discuss with employer"},
]
# Fixed demo logins, created (and kept working) on every start so that login never
# "loses" its accounts, e.g. on Vercel where the SQLite file is recreated.
# Turn off for a real launch with the environment variable DEMO_ACCOUNTS=0.
DEMO_PASSWORDS = {"admin": "Admin@12345", "employee": "Employer@123", "labor": "Worker@123"}
DEMO_ACCOUNTS_LIST = [
    {"role": "labor", "label": "Demo worker", "email": "worker@dehadiq.pk", "password": DEMO_PASSWORDS["labor"]},
    {"role": "employee", "label": "Demo employer", "email": "employer@dehadiq.pk", "password": DEMO_PASSWORDS["employee"]},
    {"role": "admin", "label": "Demo admin", "email": "admin@dehadiq.pk", "password": DEMO_PASSWORDS["admin"]},
]

# Public registration offers exactly Labor, Admin and Employee.
# "admin" additionally needs the server-side ADMIN_REGISTRATION_CODE (see register()).
ROLES = ("labor", "admin", "employee")
EMPLOYER_ROLES = ("admin", "employee")

MIN_PASSWORD_LENGTH = 8

OTP_LENGTH = 6            # digits in the SMS code
OTP_TTL = 5 * 60          # code is valid for 5 minutes
OTP_MAX_ATTEMPTS = 5      # wrong guesses allowed per code
OTP_RESEND_WAIT = 30      # seconds before another code can be requested

# Used so a wrong e-mail takes as long to reject as a wrong password.
_DUMMY_HASH = generate_password_hash("not-a-real-password")


# ---------------------------------------------------------------------------
# Data for the 3D office page (one function per department, role-aware)
# ---------------------------------------------------------------------------

DEPARTMENTS = ("reception", "employers", "workers", "jobs", "attendance", "payments", "insights")


def _rows(cursor):
    return [dict(r) for r in cursor.fetchall()]


def _public_stats(conn):
    one = lambda sql, *p: conn.execute(sql, p).fetchone()[0]
    return {
        "workers": one("SELECT COUNT(*) FROM users WHERE role='labor' AND phone_verified=1"),
        "employers": one("SELECT COUNT(*) FROM users WHERE role IN ('employee','admin') AND phone_verified=1"),
        "open_jobs": one("SELECT COUNT(*) FROM jobs WHERE status='open'"),
        "completed_jobs": one("SELECT COUNT(*) FROM jobs WHERE status='completed'"),
        "available_workers": one("SELECT COUNT(*) FROM users WHERE role='labor' AND phone_verified=1 AND availability='available'"),
    }


def dept_payload(name, user):
    """What each desk of the 3D office shows. Only the signed-in person's OWN
    records are returned; public aggregates (counts, averages) are open to everyone."""
    conn = db.get_db()
    role = user["role"] if user else None
    is_emp = role in EMPLOYER_ROLES
    stats = _public_stats(conn)

    if name == "reception":
        return {"data": {"stats": stats,
                         "user": {"name": user["name"], "role": role} if user else None}}

    if name == "employers":
        if role == "labor":
            return {"restricted": "employer", "data": {}}
        if not is_emp:
            return {"data": {"public": {"employers": stats["employers"], "open_jobs": stats["open_jobs"],
                                        "available_workers": stats["available_workers"]}}}
        uid = user["id"]
        return {"data": {
            "counts": {
                "my_jobs": conn.execute("SELECT COUNT(*) FROM jobs WHERE employer_id=?", (uid,)).fetchone()[0],
                "applications": conn.execute("SELECT COUNT(*) FROM job_applications ja JOIN jobs j ON j.id=ja.job_id WHERE j.employer_id=?", (uid,)).fetchone()[0],
                "pending": conn.execute("SELECT COUNT(*) FROM job_applications ja JOIN jobs j ON j.id=ja.job_id WHERE j.employer_id=? AND ja.status='pending'", (uid,)).fetchone()[0],
                "available_workers": stats["available_workers"]},
            "jobs": _rows(conn.execute(
                "SELECT j.id,j.title,j.category,j.status,j.location,j.daily_wage,"
                "(SELECT COUNT(*) FROM job_applications ja WHERE ja.job_id=j.id) AS applicants "
                "FROM jobs j WHERE j.employer_id=? ORDER BY j.id DESC LIMIT 5", (uid,)))}}

    if name == "workers":
        if is_emp:
            return {"data": {"available_workers": stats["available_workers"],
                             "by_skill": _rows(conn.execute(
                                 "SELECT skill AS label, COUNT(*) AS value FROM users WHERE role='labor' "
                                 "AND phone_verified=1 AND availability='available' GROUP BY skill ORDER BY value DESC"))}}
        if role != "labor":
            return {"data": {"available_workers": stats["available_workers"], "open_jobs": stats["open_jobs"]}}
        uid = user["id"]
        return {"data": {
            "profile": {"name": user["name"], "skill": user["skill"], "experience_years": user["experience_years"],
                        "area": user["area"], "availability": user["availability"]},
            "matching": _rows(conn.execute(
                "SELECT id,title,category,location,daily_wage FROM jobs WHERE status='open' "
                "AND category IN (?, 'General Labor') ORDER BY id DESC LIMIT 5", (user["skill"],))),
            "applications": _rows(conn.execute(
                "SELECT j.title, ja.status FROM job_applications ja JOIN jobs j ON j.id=ja.job_id "
                "WHERE ja.worker_id=? ORDER BY ja.id DESC LIMIT 5", (uid,)))}}

    if name == "jobs":
        data = {"open_jobs": stats["open_jobs"],
                "categories": _rows(conn.execute("SELECT category AS label, COUNT(*) AS value FROM jobs WHERE status='open' GROUP BY category ORDER BY value DESC")),
                "latest": _rows(conn.execute("SELECT id,title,category,location,daily_wage,status FROM jobs WHERE status='open' ORDER BY id DESC LIMIT 5"))}
        if user:
            if is_emp:
                data["mine"] = _rows(conn.execute("SELECT status AS label, COUNT(*) AS value FROM jobs WHERE employer_id=? GROUP BY status", (user["id"],)))
                data["applications"] = _rows(conn.execute(
                    "SELECT ja.status AS label, COUNT(*) AS value FROM job_applications ja JOIN jobs j ON j.id=ja.job_id "
                    "WHERE j.employer_id=? GROUP BY ja.status", (user["id"],)))
            else:
                data["applications"] = _rows(conn.execute("SELECT status AS label, COUNT(*) AS value FROM job_applications WHERE worker_id=? GROUP BY status", (user["id"],)))
        return {"data": data}

    if name == "attendance":
        if not user:
            return {"data": {}}
        if role == "labor":
            where, other = "ja.worker_id=?", "e.name"
            join = "JOIN users e ON e.id=j.employer_id"
        else:
            where, other = "j.employer_id=?", "w.name"
            join = "JOIN users w ON w.id=ja.worker_id"
        rows = _rows(conn.execute(
            f"SELECT a.id,a.status,a.check_in,a.check_out,a.regular_hours,a.overtime_hours,j.title,{other} AS other_name "
            f"FROM attendance a JOIN job_applications ja ON ja.id=a.application_id JOIN jobs j ON j.id=ja.job_id {join} "
            f"WHERE {where} AND ja.status='accepted' ORDER BY a.id DESC LIMIT 6", (user["id"],)))
        tot = conn.execute(
            f"SELECT COALESCE(SUM(a.regular_hours),0), COALESCE(SUM(a.overtime_hours),0) FROM attendance a "
            f"JOIN job_applications ja ON ja.id=a.application_id JOIN jobs j ON j.id=ja.job_id "
            f"WHERE {where} AND a.status IN ('submitted','verified')", (user["id"],)).fetchone()
        return {"data": {"records": rows, "regular_hours": round(tot[0], 2), "overtime_hours": round(tot[1], 2)}}

    if name == "payments":
        avg = conn.execute("SELECT AVG(daily_wage) FROM jobs WHERE daily_wage IS NOT NULL").fetchone()[0]
        data = {"average_wage": round(avg) if avg else None}
        if user:
            col = "p.worker_id" if role == "labor" else "p.employer_id"
            other = "e.name" if role == "labor" else "w.name"
            join = "JOIN users e ON e.id=p.employer_id" if role == "labor" else "JOIN users w ON w.id=p.worker_id"
            data["records"] = _rows(conn.execute(
                f"SELECT p.id,p.amount,p.overtime_amount,p.status,p.payment_method,{other} AS other_name,j.title "
                f"FROM payments p {join} JOIN attendance a ON a.id=p.attendance_id JOIN job_applications ja ON ja.id=a.application_id "
                f"JOIN jobs j ON j.id=ja.job_id WHERE {col}=? ORDER BY p.id DESC LIMIT 6", (user["id"],)))
            sums = {r[0]: r[1] for r in conn.execute(f"SELECT status, SUM(amount+overtime_amount) FROM payments p WHERE {col}=? GROUP BY status", (user["id"],))}
            data["total_paid"] = sums.get("paid", 0)
            data["awaiting"] = sums.get("recorded", 0)
            if is_emp:
                data["to_pay"] = conn.execute(
                    "SELECT COUNT(*) FROM attendance a JOIN job_applications ja ON ja.id=a.application_id JOIN jobs j ON j.id=ja.job_id "
                    "WHERE j.employer_id=? AND a.status='verified' AND NOT EXISTS (SELECT 1 FROM payments p WHERE p.attendance_id=a.id)", (user["id"],)).fetchone()[0]
        return {"data": data}

    if name == "insights":
        w = conn.execute("SELECT MIN(daily_wage), AVG(daily_wage), MAX(daily_wage) FROM jobs WHERE daily_wage IS NOT NULL").fetchone()
        perf = conn.execute("SELECT COUNT(*), COALESCE(SUM(regular_hours+overtime_hours),0) FROM attendance WHERE status='verified'").fetchone()
        data = {
            "stats": stats,
            "wages": {"min": w[0], "avg": round(w[1]) if w[1] else None, "max": w[2]},
            "jobs_by_category": _rows(conn.execute("SELECT category AS label, COUNT(*) AS value FROM jobs GROUP BY category ORDER BY value DESC LIMIT 8")),
            "workers_by_skill": _rows(conn.execute("SELECT skill AS label, COUNT(*) AS value FROM users WHERE role='labor' AND phone_verified=1 GROUP BY skill ORDER BY value DESC LIMIT 8")),
            "performance": {"verified_records": perf[0], "verified_hours": round(perf[1], 1),
                            "avg_hours": round(perf[1] / perf[0], 1) if perf[0] else 0}}
        if role == "admin":     # names of workers are shown to admins only
            data["top_workers"] = _rows(conn.execute(
                "SELECT u.name AS label, ROUND(SUM(a.regular_hours+a.overtime_hours),1) AS value FROM attendance a "
                "JOIN job_applications ja ON ja.id=a.application_id JOIN users u ON u.id=ja.worker_id "
                "WHERE a.status='verified' GROUP BY u.id ORDER BY value DESC LIMIT 5"))
        return {"data": data}

    return {"data": {}}


# ---------------------------------------------------------------------------
# App factory
# ---------------------------------------------------------------------------

def create_app(test_config=None):
    app = Flask(__name__)

    # On Vercel the project folder is read-only; only /tmp can be written to.
    # Locally everything stays in the instance/ folder as before.
    on_vercel = bool(os.environ.get("VERCEL"))
    data_dir = os.environ.get("DATA_DIR") or ("/tmp/dehadiq" if on_vercel else app.instance_path)
    Path(data_dir).mkdir(parents=True, exist_ok=True)

    app.config.update(
        SECRET_KEY=_load_secret_key(data_dir, require_env=on_vercel),
        DATABASE=os.path.join(data_dir, "dehadiq.db"),
        UPLOAD_DIR=os.path.join(data_dir, "uploads"),
        SESSION_COOKIE_SECURE=on_vercel or os.environ.get("SESSION_COOKIE_SECURE") == "1",
        SESSION_COOKIE_HTTPONLY=True,
        # While there is no SMS gateway, show the code on screen so the project
        # can be demonstrated. Set DEV_SHOW_OTP=0 when real SMS is connected.
        DEV_SHOW_OTP=os.environ.get("DEV_SHOW_OTP", "1") == "1",
        SESSION_COOKIE_SAMESITE="Lax",
        DEMO_ACCOUNTS=os.environ.get("DEMO_ACCOUNTS", "1") != "0",
        MAX_CONTENT_LENGTH=(4 if on_vercel else 6) * 1024 * 1024,  # Vercel rejects bodies over ~4.5 MB
    )
    if test_config:
        app.config.update(test_config)
        if test_config.get("TESTING") and "DEMO_ACCOUNTS" not in test_config:
            app.config["DEMO_ACCOUNTS"] = False     # keep unit tests on an empty database

    db.init_app(app)
    # Safe additive migration for databases created by earlier DehadiQ phases.
    with app.app_context():
        columns = {row[1] for row in db.get_db().execute("PRAGMA table_info(jobs)")}
        if "voice_filename" not in columns:
            db.get_db().execute("ALTER TABLE jobs ADD COLUMN voice_filename TEXT")
            db.get_db().commit()
    _register_routes(app)
    _create_admin_from_env(app)
    _seed_demo_accounts(app)
    return app


def _load_secret_key(data_path, require_env=False):
    """SECRET_KEY from the environment, else a random key saved in instance/."""
    key = os.environ.get("SECRET_KEY")
    if key:
        return key
    if require_env:
        raise RuntimeError("Set the SECRET_KEY environment variable in your hosting dashboard.")
    key_file = Path(data_path) / "secret.key"
    if not key_file.exists():
        key_file.write_text(secrets.token_hex(32), encoding="utf-8")
    return key_file.read_text(encoding="utf-8").strip()


def _csrf_token():
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_hex(16)
    return session["csrf_token"]


def _create_admin_from_env(app):
    """Create the admin from ADMIN_* environment variables (for hosts with no terminal).

    Needs ADMIN_NAME, ADMIN_EMAIL, ADMIN_CNIC, ADMIN_PHONE, ADMIN_AREA, ADMIN_PASSWORD.
    Does nothing if any are missing or the admin already exists.
    """
    env = {k: os.environ.get("ADMIN_" + k, "").strip() for k in
           ("NAME", "EMAIL", "CNIC", "PHONE", "AREA", "PASSWORD")}
    if not all(env.values()):
        return
    email = env["EMAIL"].lower()
    cnic, phone = normalize_cnic(env["CNIC"]), normalize_phone(env["PHONE"])
    if not (EMAIL_RE.fullmatch(email) and cnic and phone and 8 <= len(env["PASSWORD"]) <= 128):
        print("[ADMIN_* variables are invalid - admin not created]", flush=True)
        return
    with app.app_context():
        conn = db.get_db()
        if conn.execute("SELECT 1 FROM users WHERE email = ?", (email,)).fetchone():
            return
        try:
            conn.execute(
                "INSERT INTO users (name,email,password,role,cnic,phone,phone_verified,skill,"
                "experience_years,area,availability) VALUES (?,?,?,?,?,?,1,'N/A',0,?,'available')",
                (env["NAME"], email, generate_password_hash(env["PASSWORD"]), "admin", cnic, phone, env["AREA"]))
            conn.commit()
        except Exception:
            conn.rollback()


def _seed_demo_accounts(app):
    """Create / repair the fixed demo logins plus a little sample work data.

    Safe to run on every start: existing demo users only get their password and
    verified flag restored; sample jobs are added once, only for a brand-new demo employer.
    """
    if not app.config.get("DEMO_ACCOUNTS"):
        return
    people = {
        "labor": ("Demo Worker", "worker@dehadiq.pk", "labor", "35202-1111111-1", "03001110001", "Electrician", 5, "Gulberg, Lahore", 31.5204, 74.3587),
        "employee": ("Demo Employer", "employer@dehadiq.pk", "employee", "35202-2222222-2", "03001110002", "N/A", 0, "Shalimar, Lahore", 31.5820, 74.3794),
        "admin": ("Demo Admin", "admin@dehadiq.pk", "admin", "35202-3333333-3", "03001110003", "N/A", 0, "Lahore", 31.5497, 74.3436),
    }
    with app.app_context():
        conn = db.get_db()
        ids, fresh_employer = {}, False
        for key, (name, email, role, cnic, phone, skill, exp, area, lat, lng) in people.items():
            row = conn.execute("SELECT id, password FROM users WHERE email = ?", (email,)).fetchone()
            if row is None:
                try:
                    cur = conn.execute(
                        "INSERT INTO users (name,email,password,role,cnic,phone,phone_verified,skill,"
                        "experience_years,area,latitude,longitude,availability) VALUES (?,?,?,?,?,?,1,?,?,?,?,?,'available')",
                        (name, email, generate_password_hash(DEMO_PASSWORDS[key]), role,
                         normalize_cnic(cnic), normalize_phone(phone), skill, exp, area, lat, lng))
                    ids[key] = cur.lastrowid
                    fresh_employer = fresh_employer or key == "employee"
                except sqlite3.IntegrityError:
                    conn.rollback()     # CNIC/phone already used by a real account: skip this demo user
            else:
                ids[key] = row["id"]
                if not check_password_hash(row["password"], DEMO_PASSWORDS[key]):
                    conn.execute("UPDATE users SET password=?, phone_verified=1 WHERE id=?",
                                 (generate_password_hash(DEMO_PASSWORDS[key]), row["id"]))
        if fresh_employer and "employee" in ids and "labor" in ids:
            job_ids = []
            for j, wage in zip(DEMO_JOBS, (2200, 2500, 2300, 2000)):
                cur = conn.execute(
                    "INSERT INTO jobs (employer_id,title,category,description,location,work_date,workers_required,"
                    "daily_wage,working_hours) VALUES (?,?,?,?,?,date('now'),?,?,'8 hours')",
                    (ids["employee"], j["title"], j["category"], j["description"], j["area"], j["workers"], wage))
                job_ids.append(cur.lastrowid)
            app_id = conn.execute("INSERT INTO job_applications (job_id,worker_id,status) VALUES (?,?,'accepted')",
                                  (job_ids[1], ids["labor"])).lastrowid
            att_id = conn.execute(
                "INSERT INTO attendance (application_id,check_in,check_out,regular_hours,overtime_hours,status,employer_note) "
                "VALUES (?,datetime('now','-1 day'),datetime('now','-1 day','+10 hours'),8,2,'verified','Demo record')",
                (app_id,)).lastrowid
            conn.execute("INSERT INTO payments (attendance_id,employer_id,worker_id,amount,overtime_amount,payment_method,status) "
                         "VALUES (?,?,?,2500,500,'cash','recorded')", (att_id, ids["employee"], ids["labor"]))
        conn.commit()


# ---------------------------------------------------------------------------
# SMS + one-time codes (OTP)
# ---------------------------------------------------------------------------

def send_sms(phone, text):
    """Send an SMS to `phone`.

    No SMS gateway is connected yet, so the message is printed in the terminal
    where the server is running. To send real SMS, call your provider's API here
    (Twilio, or a local bulk-SMS service) and return True when it succeeds.
    """
    print(f"[SMS -> {phone}] {text}", flush=True)
    return True


def _hash_otp(user_id, otp):
    key = current_app.config["SECRET_KEY"].encode("utf-8")
    return hmac.new(key, f"{user_id}:{otp}".encode("utf-8"), hashlib.sha256).hexdigest()


def issue_otp(user):
    """Create a new code for `user`, 'send' it, and return it (for demo display)."""
    otp = f"{secrets.randbelow(10 ** OTP_LENGTH):0{OTP_LENGTH}d}"
    now = int(time.time())
    conn = db.get_db()
    conn.execute(
        "INSERT OR REPLACE INTO phone_otps (user_id, otp_hash, expires_at, attempts, created_at) "
        "VALUES (?, ?, ?, 0, ?)",
        (user["id"], _hash_otp(user["id"], otp), now + OTP_TTL, now),
    )
    conn.commit()
    send_sms(user["phone"],
             f"DehadiQ verification code: {otp}. Valid for {OTP_TTL // 60} minutes.")
    return otp


def flash_demo_otp(otp):
    if current_app.config["DEV_SHOW_OTP"]:
        flash(f"Demo mode - your verification code is {otp} "
              "(it is also printed in the server terminal).", "info")


def check_otp(user_id, code):
    """Return (True, "") if `code` is right, else (False, message)."""
    conn = db.get_db()
    row = conn.execute(
        "SELECT otp_hash, expires_at, attempts FROM phone_otps WHERE user_id = ?",
        (user_id,)).fetchone()

    if row is None:
        return False, "No active code. Please request a new one."
    if row["expires_at"] < int(time.time()):
        return False, "This code has expired. Please request a new one."
    if row["attempts"] >= OTP_MAX_ATTEMPTS:
        return False, "Too many wrong attempts. Please request a new code."
    if not (code.isascii() and code.isdigit() and len(code) == OTP_LENGTH):
        return False, f"Enter the {OTP_LENGTH}-digit code."

    # Count this try *before* comparing, so parallel requests cannot get around the limit.
    cur = conn.execute(
        "UPDATE phone_otps SET attempts = attempts + 1 WHERE user_id = ? AND attempts < ?",
        (user_id, OTP_MAX_ATTEMPTS))
    conn.commit()
    if cur.rowcount == 0:
        return False, "Too many wrong attempts. Please request a new code."

    if hmac.compare_digest(row["otp_hash"], _hash_otp(user_id, code)):
        return True, ""

    left = OTP_MAX_ATTEMPTS - row["attempts"] - 1
    if left > 0:
        return False, f"Incorrect code. {left} attempt(s) left."
    return False, "Incorrect code. Please request a new code."


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def dashboard_url(role):
    endpoint = {
        "labor": "labor_dashboard",
        "admin": "admin_dashboard",
        "employee": "employee_dashboard",
    }[role]
    return url_for(endpoint)


def current_user():
    user_id = session.get("user_id")
    if user_id is None:
        return None
    return db.get_db().execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()


def login_required(*roles, api=False):
    """Allow only logged-in users (optionally only the given roles)."""
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            user = current_user()
            if user is None:
                session.pop("user_id", None)   # keep any pending phone-verification
                if api:
                    return jsonify(success=False, message="Please log in first."), 401
                flash("Please log in to continue.", "error")
                return redirect(url_for("login"))
            if roles and user["role"] not in roles:
                if api:
                    return jsonify(success=False,
                                   message="You do not have permission to do this."), 403
                return redirect(dashboard_url(user["role"]))
            g.user = user
            return view(*args, **kwargs)
        return wrapped
    return decorator


def pending_user():
    """The user who registered/logged in but has not verified their phone yet."""
    user_id = session.get("pending_user_id")
    if user_id is None:
        return None
    user = db.get_db().execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    if user is None or user["phone_verified"]:
        session.pop("pending_user_id", None)
        return None
    return user


# Characters that sneak in when a password is copy-pasted or auto-filled:
# spaces, tabs, CR/LF, non-breaking space, zero-width characters, BOM.
_HIDDEN_CHARS = "\u00a0\u1680\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009" \
                "\u200a\u200b\u200c\u200d\u200e\u200f\u2028\u2029\u202f\u205f\u2060\u3000\ufeff"
_EDGE_CHARS = " \t\r\n\x0b\x0c" + _HIDDEN_CHARS


def password_has_edge_junk(password):
    """True if the password starts/ends with whitespace or a hidden character,
    or contains control characters. Such passwords are refused at registration so
    that a stored password can never differ from what a person can copy and paste."""
    if password != password.strip(_EDGE_CHARS):
        return True
    return any(unicodedata.category(ch) == "Cc" for ch in password)


def verify_password(stored_hash, password):
    """Check `password` against the stored hash. Returns True/False.

    The exact text typed is always tried first, so accounts whose password really
    contains edge spaces keep working. Only if that fails is ONE extra attempt made
    with copy/paste artefacts removed (edge whitespace, hidden characters, Unicode
    NFC form). The stored hash is never changed and nothing is truncated.
    """
    if check_password_hash(stored_hash, password):
        return True
    cleaned = unicodedata.normalize("NFC", password).strip(_EDGE_CHARS)
    return bool(cleaned) and cleaned != password and check_password_hash(stored_hash, cleaned)


def clean_identifier(value):
    """E-mail / phone as typed or pasted, without stray spaces or hidden characters."""
    return unicodedata.normalize("NFKC", value or "").strip(_EDGE_CHARS)


def admin_registration_code_ok(submitted):
    """Admin sign-up needs the secret code the system owner set in ADMIN_REGISTRATION_CODE."""
    expected = os.environ.get("ADMIN_REGISTRATION_CODE", "")
    if not expected:
        return False
    return hmac.compare_digest(submitted.encode("utf-8"), expected.encode("utf-8"))


def find_user(identifier):
    """Find a user by e-mail or by phone number."""
    identifier = clean_identifier(identifier)
    conn = db.get_db()
    if "@" in identifier:
        return conn.execute("SELECT * FROM users WHERE email = ?",
                            (identifier.lower(),)).fetchone()
    phone = normalize_phone(identifier)
    if phone:
        return conn.execute("SELECT * FROM users WHERE phone = ?", (phone,)).fetchone()
    return None


def haversine_km(lat1, lon1, lat2, lon2):
    """Distance in kilometres between two points on Earth."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    d_phi = p2 - p1
    d_lambda = math.radians(lon2 - lon1)
    a = math.sin(d_phi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(d_lambda / 2) ** 2
    return 2 * 6371.0 * math.asin(min(1.0, math.sqrt(a)))


def parse_coordinates(lat_text, lng_text):
    """Return (lat, lng) as floats, or None if missing / out of range."""
    try:
        lat, lng = float(lat_text), float(lng_text)
    except (TypeError, ValueError):
        return None
    if not (math.isfinite(lat) and math.isfinite(lng)):
        return None
    if not (-90 <= lat <= 90 and -180 <= lng <= 180):
        return None
    return lat, lng


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

def _register_routes(app):

    @app.after_request
    def no_cache(response):
        # Stops the browser "Back" button from showing a dashboard after logout.
        if request.endpoint != "static":
            response.headers["Cache-Control"] = "no-store"
        return response

    def current_lang():
        code = request.cookies.get("dq_lang", i18n.DEFAULT_LANG)
        return code if code in i18n.LANGS else i18n.DEFAULT_LANG

    @app.context_processor
    def inject_globals():
        lang = current_lang()
        return {"skills": SKILLS, "signed_in_user": current_user(), "csrf_token": _csrf_token,
                "lang": lang, "text_dir": "rtl" if lang in i18n.RTL else "ltr",
                "lang_names": i18n.LANGS, "other_lang": "en" if lang == "ur" else "ur",
                "js_strings": i18n.js_strings(lang),
                "demo_accounts": DEMO_ACCOUNTS_LIST if current_app.config.get("DEMO_ACCOUNTS") else []}

    @app.after_request
    def translate_response(response):
        # Urdu: swap the visible English text of rendered pages (see i18n.py).
        if (current_lang() == "ur" and response.mimetype == "text/html"
                and not response.direct_passthrough and response.status_code != 304):
            response.set_data(i18n.translate_html(response.get_data(as_text=True)))
        return response

    @app.route("/lang/<code>")
    def set_language(code):
        if code not in i18n.LANGS:
            code = i18n.DEFAULT_LANG
        ref = urlparse(request.referrer or "")
        target = (ref.path + ("?" + ref.query if ref.query else "")) if ref.netloc == request.host and ref.path else url_for("index")
        resp = redirect(target)
        resp.set_cookie("dq_lang", code, max_age=365 * 24 * 3600, samesite="Lax",
                        secure=bool(current_app.config["SESSION_COOKIE_SECURE"]))
        return resp

    @app.before_request
    def csrf_protect():
        # Every POST must carry the secret token that was put in the page's form.
        if request.method == "POST":
            sent = request.form.get("csrf_token") or request.headers.get("X-CSRF-Token", "")
            expected = session.get("csrf_token", "")
            if not expected or not hmac.compare_digest(sent, expected):
                if request.path.startswith("/api/"):
                    return jsonify(success=False, message="Session expired. Refresh the page and try again."), 400
                flash("Your session expired. Please try again.", "error")
                return redirect(request.referrer or url_for("index"))

    # ----- public pages ----------------------------------------------------

    @app.route("/")
    def index():
        return render_template("office.html", stats=_public_stats(db.get_db()))

    @app.route("/classic")
    def classic_home():
        """The original (non-3D) home page, kept as a light fallback."""
        return render_template("classic.html")

    @app.route("/api/dept/<name>")
    def api_dept(name):
        if name not in DEPARTMENTS:
            return jsonify(success=False, message="Unknown department."), 404
        user = current_user()
        return jsonify(success=True, dept=name, authenticated=bool(user),
                       role=user["role"] if user else None, **dept_payload(name, user))

    @app.route("/find-workers")
    def find_workers():
        rows = db.get_db().execute(
            "SELECT id, name, skill, experience_years, area, availability FROM users "
            "WHERE role = 'labor' AND phone_verified = 1 AND availability = 'available' "
            "ORDER BY created_at DESC"
        ).fetchall()
        workers = [{**dict(row), "summary": f"Registered DehadiQ worker offering {row['skill'].lower()} services."}
                   for row in rows]
        return render_template("find_workers.html", workers=workers, live_workers=True)

    @app.route("/jobs")
    def jobs():
        rows = db.get_db().execute(
            "SELECT jobs.*, users.name AS employer_name FROM jobs "
            "JOIN users ON users.id = jobs.employer_id "
            "WHERE jobs.status = 'open' ORDER BY jobs.created_at DESC"
        ).fetchall()
        return render_template("jobs.html", jobs=rows, live_jobs=True)

    @app.route("/worker/<int:worker_id>")
    def worker_profile(worker_id):
        row = db.get_db().execute(
            "SELECT id, name, skill, experience_years, area, availability FROM users "
            "WHERE id = ? AND role = 'labor' AND phone_verified = 1", (worker_id,)
        ).fetchone()
        if row is None:
            return render_template("error.html", code=404, message="Worker profile was not found."), 404
        worker = {**dict(row), "summary": f"Registered DehadiQ worker offering {row['skill'].lower()} services."}
        return render_template("worker_profile.html", worker=worker, live_profile=True)

    @app.route("/post-job", methods=["GET", "POST"])
    @login_required(*EMPLOYER_ROLES)
    def post_job():
        form = {key: request.form.get(key, "").strip() for key in (
            "title", "category", "description", "location", "work_date",
            "workers_required", "daily_wage", "working_hours")}
        errors = []
        if request.method == "POST":
            if not form["title"] or len(form["title"]) > 100:
                errors.append("Enter a job title (up to 100 characters).")
            if form["category"] not in SKILLS:
                errors.append("Select a valid work category.")
            if not form["description"] or len(form["description"]) > 200:
                errors.append("Enter a work description (up to 200 characters).")
            if not form["location"] or len(form["location"]) > 150:
                errors.append("Enter the work area / location.")
            try:
                count = int(form["workers_required"])
                if not 1 <= count <= 100:
                    raise ValueError
            except (TypeError, ValueError):
                count = 0
                errors.append("Workers required must be between 1 and 100.")
            wage = None
            if form["daily_wage"]:
                try:
                    wage = int(form["daily_wage"])
                    if not 1 <= wage <= 1000000:
                        raise ValueError
                except (TypeError, ValueError):
                    errors.append("Enter a valid daily wage amount in PKR.")
            if form["work_date"]:
                try:
                    from datetime import date
                    date.fromisoformat(form["work_date"])
                except ValueError:
                    errors.append("Select a valid work start date.")

            image = request.files.get("job_image")
            voice = request.files.get("voice_message")
            voice_filename = None
            if voice and voice.filename:
                ext = voice.filename.rsplit(".", 1)[-1].lower() if "." in voice.filename else "webm"
                if ext not in {"webm", "ogg", "mp3", "wav", "m4a"}: errors.append("Voice message must be WebM, OGG, MP3, WAV or M4A.")
                else: voice_filename = f"voice_{secrets.token_hex(12)}.{ext}"
            image_filename = None
            if image and image.filename:
                allowed = {"png", "jpg", "jpeg", "webp"}
                ext = image.filename.rsplit(".", 1)[-1].lower() if "." in image.filename else ""
                if ext not in allowed:
                    errors.append("Job image must be PNG, JPG or WebP.")
                else:
                    image_filename = f"job_{secrets.token_hex(12)}.{ext}"

            if not errors:
                if image_filename:
                    upload_dir = Path(current_app.config["UPLOAD_DIR"]) / "jobs"
                    upload_dir.mkdir(parents=True, exist_ok=True)
                    image.save(upload_dir / secure_filename(image_filename))
                if voice_filename:
                    voice_dir = Path(current_app.config["UPLOAD_DIR"]) / "voice"
                    voice_dir.mkdir(parents=True, exist_ok=True)
                    voice.save(voice_dir / secure_filename(voice_filename))
                conn = db.get_db()
                conn.execute(
                    "INSERT INTO jobs (employer_id, title, category, description, location, "
                    "work_date, workers_required, daily_wage, working_hours, image_filename, voice_filename) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (g.user["id"], form["title"], form["category"], form["description"],
                     form["location"], form["work_date"] or None, count, wage,
                     form["working_hours"] or None, image_filename, voice_filename))
                conn.commit()
                flash("Your job has been published successfully.", "success")
                return redirect(url_for("jobs"))

        return render_template("post_job.html", form=form, errors=errors)

    @app.route("/jobs/<int:job_id>/apply", methods=["POST"])
    @login_required("labor")
    def apply_for_job(job_id):
        conn = db.get_db()
        job = conn.execute("SELECT id FROM jobs WHERE id = ? AND status = 'open'", (job_id,)).fetchone()
        if job is None:
            flash("This job is no longer available.", "error")
            return redirect(url_for("jobs"))
        try:
            conn.execute("INSERT INTO job_applications (job_id, worker_id) VALUES (?, ?)",
                         (job_id, g.user["id"]))
            employer = conn.execute("SELECT employer_id,title FROM jobs WHERE id=?", (job_id,)).fetchone()
            if employer: notify(employer["employer_id"], f"A worker applied for your job: {employer['title']}.")
            conn.commit()
            flash("Your application has been submitted.", "success")
        except sqlite3.IntegrityError:
            flash("You have already applied for this job.", "info")
        return redirect(url_for("jobs"))

    @app.route("/register", methods=["GET", "POST"])
    def register():
        if request.method == "GET":
            return render_template("register.html", form={}, errors=[])

        form = {key: request.form.get(key, "").strip() for key in (
            "name", "email", "cnic", "phone", "role", "skill", "experience_years",
            "area", "latitude", "longitude")}
        password = request.form.get("password", "")
        errors = []

        def fail():
            return render_template("register.html", form=form, errors=errors), 400

        # --- check every field ---
        if not 2 <= len(form["name"]) <= 100:
            errors.append("Enter your full name (2 to 100 characters).")

        email = form["email"].lower()
        if not EMAIL_RE.fullmatch(email) or len(email) > 150:
            errors.append("Enter a valid email address.")

        cnic = normalize_cnic(form["cnic"])
        if cnic is None:
            errors.append("Enter a valid 13-digit CNIC, for example 35202-1234567-1.")

        phone = normalize_phone(form["phone"])
        if phone is None:
            errors.append("Enter a valid Pakistani mobile number, for example 0300-1234567.")

        if not MIN_PASSWORD_LENGTH <= len(password) <= 128:
            errors.append(f"Password must be at least {MIN_PASSWORD_LENGTH} characters.")
        elif password_has_edge_junk(password):
            errors.append("Password cannot start or end with a space or hidden character "
                          "(these are often added by accident when copy-pasting).")

        role = form["role"]
        if role not in ROLES:
            errors.append("Please select Labor, Admin or Employee.")
        elif role == "admin":
            # Admin accounts are never open to the public: the system owner must
            # share the secret ADMIN_REGISTRATION_CODE (set on the server).
            if not os.environ.get("ADMIN_REGISTRATION_CODE"):
                errors.append("Admin registration is disabled. Ask the system owner to create your admin account.")
            elif not admin_registration_code_ok(request.form.get("admin_code", "").strip()):
                errors.append("The Admin authorization code is incorrect.")

        skill, experience = "N/A", 0
        if role == "labor":
            skill = form["skill"]
            if skill not in SKILLS:
                errors.append("Please select your skill.")
            if form["experience_years"]:
                try:
                    experience = int(form["experience_years"])
                    if not 0 <= experience <= 60:
                        raise ValueError
                except ValueError:
                    errors.append("Experience must be a number between 0 and 60.")

        if not form["area"] or len(form["area"]) > 150:
            errors.append("Enter your area / city (up to 150 characters).")

        coords = parse_coordinates(form["latitude"], form["longitude"])
        if coords is None:
            errors.append("Please detect your location or choose it on the map.")

        if errors:
            return fail()

        # --- already registered? (only verified accounts block a new sign-up) ---
        conn = db.get_db()
        existing = conn.execute(
            "SELECT email, cnic, phone, phone_verified FROM users "
            "WHERE email = ? OR cnic = ? OR phone = ?", (email, cnic, phone)).fetchall()
        taken = [row for row in existing if row["phone_verified"]]
        if any(row["email"].lower() == email for row in taken):
            errors.append("This email is already registered.")
        if any(row["cnic"] == cnic for row in taken):
            errors.append("An account with this CNIC already exists.")
        if any(row["phone"] == phone for row in taken):
            errors.append("An account with this phone number already exists.")

        # Stops someone from using this form to spam a phone with SMS codes.
        if not errors and conn.execute(
                "SELECT 1 FROM users WHERE phone = ? AND phone_verified = 0 "
                "AND created_at > datetime('now', '-60 seconds')", (phone,)).fetchone():
            errors.append("A code was just sent to this number. Please wait a minute and try again.")

        if errors:
            return fail()

        try:
            # Sign-ups that were never verified are abandoned - replace them.
            conn.execute(
                "DELETE FROM users WHERE phone_verified = 0 "
                "AND (email = ? OR cnic = ? OR phone = ?)", (email, cnic, phone))
            cur = conn.execute(
                "INSERT INTO users (name, email, password, role, cnic, phone, skill, "
                "experience_years, area, latitude, longitude) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (form["name"], email, generate_password_hash(password), role, cnic, phone,
                 skill, experience, form["area"], coords[0], coords[1]))
            conn.commit()
        except sqlite3.IntegrityError:
            conn.rollback()
            errors.append("This email, CNIC or phone number is already registered.")
            return fail()

        user = {"id": cur.lastrowid, "phone": phone}
        otp = issue_otp(user)
        session.clear()
        session["pending_user_id"] = user["id"]
        flash("Account created. Please verify your phone number to finish.", "success")
        flash_demo_otp(otp)
        return redirect(url_for("verify_phone"))

    @app.route("/verify-phone", methods=["GET", "POST"])
    def verify_phone():
        user = pending_user()
        if user is None:
            return redirect(url_for("login"))

        if request.method == "POST":
            ok, message = check_otp(user["id"], request.form.get("otp", "").strip())
            if ok:
                conn = db.get_db()
                conn.execute("UPDATE users SET phone_verified = 1 WHERE id = ?", (user["id"],))
                conn.execute("DELETE FROM phone_otps WHERE user_id = ?", (user["id"],))
                conn.commit()
                session.pop("pending_user_id", None)
                flash("Phone number verified. You can log in now.", "success")
                return redirect(url_for("login"))
            flash(message, "error")

        return render_template("verify_phone.html", phone=mask_phone(user["phone"]))

    @app.route("/resend-otp", methods=["POST"])
    def resend_otp():
        user = pending_user()
        if user is None:
            return redirect(url_for("login"))

        row = db.get_db().execute(
            "SELECT created_at FROM phone_otps WHERE user_id = ?", (user["id"],)).fetchone()
        wait = OTP_RESEND_WAIT - (int(time.time()) - row["created_at"]) if row else 0
        if wait > 0:
            flash(f"Please wait {wait} seconds before requesting another code.", "error")
        else:
            flash_demo_otp(issue_otp(user))
            flash("A new code has been sent.", "success")
        return redirect(url_for("verify_phone"))

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "GET":
            return render_template("login.html", identifier="")

        identifier = clean_identifier(request.form.get("identifier", ""))
        password = request.form.get("password", "")

        if not identifier or not password:
            flash("Please enter your email or phone number and your password.", "error")
            return render_template("login.html", identifier=identifier), 400

        user = find_user(identifier)
        password_ok = verify_password(user["password"] if user else _DUMMY_HASH, password)
        if user is None or not password_ok:
            flash("Incorrect email / phone number or password.", "error")
            return render_template("login.html", identifier=identifier), 401

        session.clear()
        if not user["phone_verified"]:
            session["pending_user_id"] = user["id"]
            flash("Please verify your phone number to continue.", "info")
            flash_demo_otp(issue_otp(user))
            return redirect(url_for("verify_phone"))

        session["user_id"] = user["id"]
        return redirect(dashboard_url(user["role"]))

    @app.route("/logout")
    def logout():
        session.clear()
        flash("You have been logged out.", "success")
        return redirect(url_for("index"))

    # ----- dashboards ------------------------------------------------------

    @app.route("/labor-dashboard")
    @login_required("labor")
    def labor_dashboard():
        user = g.user
        conn = db.get_db()
        available_jobs = conn.execute(
            "SELECT COUNT(*) FROM jobs WHERE status = 'open' AND category IN (?, 'General Labor')",
            (user["skill"],)).fetchone()[0]
        applications = conn.execute(
            "SELECT COUNT(*) FROM job_applications WHERE worker_id = ?", (user["id"],)).fetchone()[0]
        my_jobs = conn.execute(
            "SELECT jobs.*, job_applications.status AS application_status "
            "FROM job_applications JOIN jobs ON jobs.id = job_applications.job_id "
            "WHERE job_applications.worker_id = ? ORDER BY job_applications.applied_at DESC LIMIT 8",
            (user["id"],)).fetchall()
        recent_jobs = conn.execute(
            "SELECT * FROM jobs WHERE status = 'open' AND category IN (?, 'General Labor') "
            "ORDER BY created_at DESC LIMIT 8", (user["skill"],)).fetchall()
        pending_offers = conn.execute("SELECT ja.id AS application_id,j.title,j.location FROM job_applications ja JOIN jobs j ON j.id=ja.job_id WHERE ja.worker_id=? AND ja.status='pending' AND EXISTS (SELECT 1 FROM ivr_requests ir WHERE ir.application_id=ja.id AND ir.response='pending') ORDER BY ja.applied_at DESC", (user["id"],)).fetchall()
        return render_template(
            "labor_dashboard.html", user=user, available_jobs=available_jobs,
            applications=applications, my_jobs=my_jobs, recent_jobs=recent_jobs,
            pending_offers=pending_offers,
            phone=mask_phone(user["phone"]), cnic=mask_cnic(user["cnic"]))

    def employer_dashboard(label, intro):
        conn = db.get_db()
        available = conn.execute(
            "SELECT COUNT(*) FROM users WHERE role = 'labor' AND availability = 'available' "
            "AND phone_verified = 1").fetchone()[0]
        job_count = conn.execute("SELECT COUNT(*) FROM jobs WHERE employer_id = ?", (g.user["id"],)).fetchone()[0]
        application_count = conn.execute(
            "SELECT COUNT(*) FROM job_applications JOIN jobs ON jobs.id = job_applications.job_id "
            "WHERE jobs.employer_id = ?", (g.user["id"],)).fetchone()[0]
        return render_template("employer_dashboard.html", user=g.user, label=label,
                               intro=intro, available_labor=available,
                               job_count=job_count, application_count=application_count)

    @app.route("/admin-dashboard")
    @login_required("admin")
    def admin_dashboard():
        return employer_dashboard(
            "ADMIN / EMPLOYEE DASHBOARD",
            "Manage work opportunities and connect suitable workers with available jobs.")

    @app.route("/employee-dashboard")
    @login_required("employee")
    def employee_dashboard():
        return employer_dashboard(
            "EMPLOYEE DASHBOARD",
            "Find available daily-wage workers near your location based on the skill you need.")

    # ----- Phase 3: application decisions and attendance ------------------
    @app.route("/manage-applications")
    @login_required(*EMPLOYER_ROLES)
    def manage_applications():
        rows = db.get_db().execute("SELECT ja.id AS application_id, ja.status AS application_status, ja.applied_at, j.title, j.location, u.name AS worker_name, u.skill, u.experience_years, u.area FROM job_applications ja JOIN jobs j ON j.id=ja.job_id JOIN users u ON u.id=ja.worker_id WHERE j.employer_id=? ORDER BY ja.applied_at DESC", (g.user["id"],)).fetchall()
        return render_template("manage_applications.html", applications=rows)

    @app.route("/applications/<int:application_id>/decision", methods=["POST"])
    @login_required(*EMPLOYER_ROLES)
    def decide_application(application_id):
        decision=request.form.get("decision", "")
        if decision not in ("accepted", "rejected"):
            flash("Invalid application decision.", "error")
            return redirect(url_for("manage_applications"))
        conn=db.get_db(); row=conn.execute("SELECT ja.id, ja.status FROM job_applications ja JOIN jobs j ON j.id=ja.job_id WHERE ja.id=? AND j.employer_id=?",(application_id,g.user["id"])).fetchone()
        if row is None: flash("Application not found.", "error")
        elif row["status"] != "pending": flash("Only pending applications can be decided.", "error")
        else:
            worker = conn.execute("SELECT worker_id FROM job_applications WHERE id=?", (application_id,)).fetchone()
            conn.execute("UPDATE job_applications SET status=? WHERE id=?",(decision,application_id))
            if worker: notify(worker["worker_id"], f"Your job application has been {decision}.")
            if decision=="accepted": conn.execute("INSERT OR IGNORE INTO attendance(application_id) VALUES(?)",(application_id,))
            conn.commit(); flash("Application "+decision+".", "success")
        return redirect(url_for("manage_applications"))

    @app.route("/attendance")
    @login_required("labor", *EMPLOYER_ROLES)
    def attendance_dashboard():
        conn=db.get_db()
        if g.user["role"]=="labor":
            rows=conn.execute("SELECT a.*,ja.id AS application_id,j.title,j.location,e.name AS other_name FROM attendance a JOIN job_applications ja ON ja.id=a.application_id JOIN jobs j ON j.id=ja.job_id JOIN users e ON e.id=j.employer_id WHERE ja.worker_id=? AND ja.status='accepted' ORDER BY a.id DESC",(g.user["id"],)).fetchall()
        else:
            rows=conn.execute("SELECT a.*,ja.id AS application_id,j.title,j.location,w.name AS other_name FROM attendance a JOIN job_applications ja ON ja.id=a.application_id JOIN jobs j ON j.id=ja.job_id JOIN users w ON w.id=ja.worker_id WHERE j.employer_id=? AND ja.status='accepted' ORDER BY a.id DESC",(g.user["id"],)).fetchall()
        return render_template("attendance.html",records=rows,is_labor=g.user["role"]=="labor")

    @app.route("/attendance/<int:application_id>/check-in",methods=["POST"])
    @login_required("labor")
    def attendance_check_in(application_id):
        from datetime import datetime
        conn=db.get_db(); row=conn.execute("SELECT a.id,a.status FROM attendance a JOIN job_applications ja ON ja.id=a.application_id WHERE ja.id=? AND ja.worker_id=? AND ja.status='accepted'",(application_id,g.user["id"])).fetchone()
        if row is None or row["status"]!="pending": flash("Check-in is not available for this job.","error")
        else:
            conn.execute("UPDATE attendance SET check_in=?,status='checked_in',updated_at=CURRENT_TIMESTAMP WHERE id=?",(datetime.now().isoformat(timespec='minutes'),row["id"]));conn.commit();flash("Check-in recorded.","success")
        return redirect(url_for("attendance_dashboard"))

    @app.route("/attendance/<int:application_id>/check-out",methods=["POST"])
    @login_required("labor")
    def attendance_check_out(application_id):
        from datetime import datetime
        conn=db.get_db(); row=conn.execute("SELECT a.id,a.check_in,a.status,j.working_hours FROM attendance a JOIN job_applications ja ON ja.id=a.application_id JOIN jobs j ON j.id=ja.job_id WHERE ja.id=? AND ja.worker_id=? AND ja.status='accepted'",(application_id,g.user["id"])).fetchone()
        if row is None or row["status"]!="checked_in": flash("Check in before checking out.","error")
        else:
            start=datetime.fromisoformat(row["check_in"]); end=datetime.now(); total=max(0,(end-start).total_seconds()/3600)
            match=re.search(r"(\d+(?:\.\d+)?)",row["working_hours"] or ""); scheduled=float(match.group(1)) if match else 8.0
            regular=round(min(total,scheduled),2); overtime=round(max(0,total-scheduled),2)
            conn.execute("UPDATE attendance SET check_out=?,regular_hours=?,overtime_hours=?,status='submitted',updated_at=CURRENT_TIMESTAMP WHERE id=?",(end.isoformat(timespec='minutes'),regular,overtime,row["id"]));conn.commit();flash("Hours submitted for employer verification.","success")
        return redirect(url_for("attendance_dashboard"))

    @app.route("/attendance/<int:attendance_id>/verify",methods=["POST"])
    @login_required(*EMPLOYER_ROLES)
    def verify_attendance(attendance_id):
        conn=db.get_db(); row=conn.execute("SELECT a.id FROM attendance a JOIN job_applications ja ON ja.id=a.application_id JOIN jobs j ON j.id=ja.job_id WHERE a.id=? AND j.employer_id=? AND a.status='submitted'",(attendance_id,g.user["id"])).fetchone()
        if row is None: flash("Submitted attendance record not found.","error")
        else:
            conn.execute("UPDATE attendance SET status='verified',employer_note=?,updated_at=CURRENT_TIMESTAMP WHERE id=?",(request.form.get("employer_note","").strip()[:250],attendance_id));conn.commit();flash("Attendance verified.","success")
        return redirect(url_for("attendance_dashboard"))

    # ----- Remaining project phases: wage AI, GPS, IVR, payments, disputes -----
    def notify(user_id, message):
        db.get_db().execute("INSERT INTO notifications(user_id,message) VALUES(?,?)", (user_id, message[:250]))

    @app.route("/wage-estimator", methods=["GET", "POST"])
    def wage_estimator():
        estimate = None
        form = {k: request.form.get(k, "").strip() for k in ("category", "area", "experience_years")}
        if request.method == "POST":
            errors=[]
            if form['category'] not in SKILLS: errors.append('Select a valid work category.')
            if not form['area'] or len(form['area'])>150: errors.append('Enter a city or area.')
            try: exp=max(0,min(60,int(form['experience_years'] or 0)))
            except ValueError: exp=0; errors.append('Experience must be a whole number.')
            if not errors:
                # Explainable baseline estimate for prototype; not a trained ML model or live market feed.
                base_rates={'General Labor':1500,'Mason':2200,'Electrician':2500,'Plumber':2300,'Painter':2000,'Carpenter':2400,'Welder':2600,'AC Technician':2800,'Cleaner':1400}
                base=base_rates[form['category']]
                premium=min(0.30, exp*0.025)
                area_factor=1.0
                if any(x in form['area'].lower() for x in ('gulberg','dha','cantt','model town')): area_factor=1.12
                mid=round(base*(1+premium)*area_factor/50)*50
                estimate={'minimum':round(mid*.85/50)*50,'maximum':round(mid*1.15/50)*50,'basis':'Illustrative Lahore/Pakistan baseline by trade, experience and area adjustment. Confirm the final wage with workers.'}
                conn=db.get_db(); conn.execute('INSERT INTO wage_estimates(user_id,category,area,experience_years,estimated_min,estimated_max,basis) VALUES(?,?,?,?,?,?,?)',(session.get('user_id'),form['category'],form['area'],exp,estimate['minimum'],estimate['maximum'],estimate['basis'])); conn.commit()
            if errors: flash(' '.join(errors),'error')
        return render_template('wage_estimator.html',form=form,estimate=estimate)

    @app.route('/location/update', methods=['POST'])
    @login_required('labor')
    def update_location():
        coords=parse_coordinates(request.form.get('latitude'),request.form.get('longitude'))
        if not coords: flash('Valid GPS coordinates were not received. Allow location permission and retry.','error')
        else:
            db.get_db().execute('UPDATE users SET latitude=?,longitude=? WHERE id=?',(coords[0],coords[1],g.user['id'])); db.get_db().commit(); flash('Your approximate location has been updated for worker matching.','success')
        return redirect(request.referrer or url_for('labor_dashboard'))

    @app.route('/ivr/<int:application_id>', methods=['POST'])
    @login_required(*EMPLOYER_ROLES)
    def create_ivr_request(application_id):
        conn=db.get_db(); row=conn.execute('SELECT ja.worker_id,u.phone,j.employer_id FROM job_applications ja JOIN users u ON u.id=ja.worker_id JOIN jobs j ON j.id=ja.job_id WHERE ja.id=? AND j.employer_id=? AND ja.status="pending"',(application_id,g.user['id'])).fetchone()
        if not row: flash('Pending application not found.','error')
        else:
            conn.execute('INSERT INTO ivr_requests(application_id,worker_id,phone,response,channel) VALUES(?,?,?,"pending","demo")',(application_id,row['worker_id'],row['phone']))
            notify(row['worker_id'],'A voice/IVR job offer is waiting. Please log in and accept or decline the application.')
            conn.commit(); flash('Demo IVR request logged. No real phone call was placed; connect a telephony provider for live calls.','info')
        return redirect(url_for('manage_applications'))

    @app.route('/applications/<int:application_id>/respond', methods=['POST'])
    @login_required('labor')
    def respond_application(application_id):
        response=request.form.get('response')
        if response not in ('accepted','declined'): flash('Choose accept or decline.','error')
        else:
            conn=db.get_db(); row=conn.execute('SELECT id FROM job_applications WHERE id=? AND worker_id=? AND status="pending"',(application_id,g.user['id'])).fetchone()
            if row:
                conn.execute('UPDATE job_applications SET status=? WHERE id=?',(response,application_id))
                conn.execute('UPDATE ivr_requests SET response=? WHERE application_id=? AND worker_id=? AND response="pending"',(response,application_id,g.user['id']))
                if response=='accepted': conn.execute('INSERT OR IGNORE INTO attendance(application_id) VALUES(?)',(application_id,))
                conn.commit(); flash('Your response has been recorded.','success')
            else: flash('This application is no longer pending.','error')
        return redirect(url_for('labor_dashboard'))

    @app.route('/notifications')
    @login_required()
    def notifications_page():
        conn=db.get_db(); rows=conn.execute('SELECT * FROM notifications WHERE user_id=? ORDER BY id DESC LIMIT 100',(g.user['id'],)).fetchall()
        conn.execute('UPDATE notifications SET is_read=1 WHERE user_id=?',(g.user['id'],)); conn.commit()
        return render_template('notifications.html',notifications=rows)

    @app.route('/payments', methods=['GET','POST'])
    @login_required('admin','employee')
    def payments_page():
        conn=db.get_db()
        if request.method=='POST':
            attendance_id=request.form.get('attendance_id','')
            try: amount=int(request.form.get('amount','0')); overtime=int(request.form.get('overtime_amount','0'))
            except ValueError: amount=overtime=0
            method=request.form.get('payment_method','cash')
            if amount<1 or overtime<0 or method not in ('cash','bank','mobile_wallet'): flash('Enter valid payment details.','error')
            else:
                rec=conn.execute('SELECT a.id,ja.worker_id FROM attendance a JOIN job_applications ja ON ja.id=a.application_id JOIN jobs j ON j.id=ja.job_id WHERE a.id=? AND j.employer_id=? AND a.status="verified"',(attendance_id,g.user['id'])).fetchone()
                if not rec: flash('Only verified attendance can be recorded for payment.','error')
                else:
                    try:
                        conn.execute('INSERT INTO payments(attendance_id,employer_id,worker_id,amount,overtime_amount,payment_method) VALUES(?,?,?,?,?,?)',(rec['id'],g.user['id'],rec['worker_id'],amount,overtime,method)); notify(rec['worker_id'],f'Payment record created: PKR {amount+overtime}.'); conn.commit(); flash('Payment record saved. This records payment; it does not transfer money.','success')
                    except sqlite3.IntegrityError: flash('A payment record already exists for this attendance.','error')
        rows=conn.execute('SELECT a.id AS attendance_id,j.title,w.name AS worker_name,a.regular_hours,a.overtime_hours FROM attendance a JOIN job_applications ja ON ja.id=a.application_id JOIN jobs j ON j.id=ja.job_id JOIN users w ON w.id=ja.worker_id WHERE j.employer_id=? AND a.status="verified" ORDER BY a.id DESC',(g.user['id'],)).fetchall()
        payments=conn.execute('SELECT p.*,u.name AS worker_name,j.title FROM payments p JOIN users u ON u.id=p.worker_id JOIN attendance a ON a.id=p.attendance_id JOIN job_applications ja ON ja.id=a.application_id JOIN jobs j ON j.id=ja.job_id WHERE p.employer_id=? ORDER BY p.id DESC',(g.user['id'],)).fetchall()
        return render_template('payments.html',eligible=rows,payments=payments)

    @app.route('/payments/<int:payment_id>/mark-paid',methods=['POST'])
    @login_required('admin','employee')
    def mark_paid(payment_id):
        conn=db.get_db(); row=conn.execute('SELECT worker_id FROM payments WHERE id=? AND employer_id=? AND status="recorded"',(payment_id,g.user['id'])).fetchone()
        if row:
            conn.execute('UPDATE payments SET status="paid",paid_at=CURRENT_TIMESTAMP WHERE id=?',(payment_id,)); notify(row['worker_id'],'Employer marked your payment as paid.'); conn.commit(); flash('Payment status updated. No money transfer was initiated.','success')
        else: flash('Payment record not found or already updated.','error')
        return redirect(url_for('payments_page'))

    @app.route('/disputes',methods=['GET','POST'])
    @login_required('labor','admin','employee')
    def disputes_page():
        conn=db.get_db()
        if request.method=='POST':
            try: pid=int(request.form.get('payment_id','0'))
            except ValueError: pid=0
            reason=request.form.get('reason','').strip(); details=request.form.get('details','').strip()
            row=conn.execute('SELECT * FROM payments WHERE id=? AND (worker_id=? OR employer_id=?)',(pid,g.user['id'],g.user['id'])).fetchone()
            if not row or not reason or len(details)<10: flash('Select your payment and explain the issue (at least 10 characters).','error')
            else:
                conn.execute('INSERT INTO disputes(payment_id,raised_by,reason,details) VALUES(?,?,?,?)',(pid,g.user['id'],reason,details[:2000])); other=row['worker_id'] if row['employer_id']==g.user['id'] else row['employer_id']; notify(other,'A payment dispute has been opened. Review it in DehadiQ.'); conn.commit(); flash('Dispute submitted for review.','success')
        if g.user['role']=='admin': rows=conn.execute('SELECT d.*,p.amount,u.name AS raised_by_name FROM disputes d JOIN payments p ON p.id=d.payment_id JOIN users u ON u.id=d.raised_by ORDER BY d.id DESC').fetchall()
        else: rows=conn.execute('SELECT d.*,p.amount,u.name AS raised_by_name FROM disputes d JOIN payments p ON p.id=d.payment_id JOIN users u ON u.id=d.raised_by WHERE p.worker_id=? OR p.employer_id=? ORDER BY d.id DESC',(g.user['id'],g.user['id'])).fetchall()
        payments=conn.execute('SELECT * FROM payments WHERE worker_id=? OR employer_id=?',(g.user['id'],g.user['id'])).fetchall()
        return render_template('disputes.html',disputes=rows,payments=payments,is_admin=g.user['role']=='admin')

    @app.route('/disputes/<int:dispute_id>/resolve',methods=['POST'])
    @login_required('admin')
    def resolve_dispute(dispute_id):
        status=request.form.get('status'); resolution=request.form.get('resolution','').strip()
        if status not in ('under_review','resolved','rejected') or not resolution: flash('Provide a valid status and resolution note.','error')
        else:
            conn=db.get_db(); cur=conn.execute('UPDATE disputes SET status=?,resolution=?,updated_at=CURRENT_TIMESTAMP WHERE id=?',(status,resolution[:2000],dispute_id)); conn.commit(); flash('Dispute updated.' if cur.rowcount else 'Dispute not found.','success' if cur.rowcount else 'error')
        return redirect(url_for('disputes_page'))

    @app.route('/reports')
    @login_required('admin')
    def reports_page():
        conn=db.get_db()
        stats={ 'users':conn.execute('SELECT COUNT(*) FROM users').fetchone()[0], 'workers':conn.execute("SELECT COUNT(*) FROM users WHERE role='labor'").fetchone()[0], 'jobs':conn.execute('SELECT COUNT(*) FROM jobs').fetchone()[0], 'applications':conn.execute('SELECT COUNT(*) FROM job_applications').fetchone()[0], 'verified_attendance':conn.execute("SELECT COUNT(*) FROM attendance WHERE status='verified'").fetchone()[0], 'payments':conn.execute('SELECT COALESCE(SUM(amount+overtime_amount),0) FROM payments').fetchone()[0], 'open_disputes':conn.execute("SELECT COUNT(*) FROM disputes WHERE status IN ('open','under_review')").fetchone()[0] }
        return render_template('reports.html',stats=stats)

    # ----- API: nearby workers --------------------------------------------

    @app.route("/api/nearby-labors", methods=["POST"])
    @login_required(*EMPLOYER_ROLES, api=True)
    def nearby_labors():
        coords = parse_coordinates(request.form.get("latitude"), request.form.get("longitude"))
        if coords is None:
            return jsonify(success=False, message="Your location is required."), 400
        lat, lng = coords

        skill = request.form.get("skill", "").strip()
        if skill and skill not in SKILLS:
            return jsonify(success=False, message="Unknown skill."), 400

        sql = ("SELECT id, name, skill, experience_years, area, latitude, longitude "
               "FROM users WHERE role = 'labor' AND availability = 'available' "
               "AND phone_verified = 1 AND latitude IS NOT NULL AND longitude IS NOT NULL")
        params = []
        if skill:
            sql += " AND skill = ?"
            params.append(skill)

        found = []
        for row in db.get_db().execute(sql, params):
            distance = haversine_km(lat, lng, row["latitude"], row["longitude"])
            found.append((distance, row))
        found.sort(key=lambda item: item[0])

        workers = [{
            "id": row["id"],
            "name": row["name"],
            "skill": row["skill"],
            "experience_years": row["experience_years"],
            "area": row["area"],
            # rounded to ~100 m so a worker's exact home position is not exposed
            "latitude": round(row["latitude"], 3),
            "longitude": round(row["longitude"], 3),
            "distance": round(distance, 2),
        } for distance, row in found[:20]]

        return jsonify(success=True, count=len(workers), workers=workers)

    # ----- errors ----------------------------------------------------------

    @app.errorhandler(404)
    @app.errorhandler(405)
    @app.errorhandler(500)
    def error_page(error):
        code = getattr(error, "code", 500) or 500
        message = {404: "Page not found.", 405: "This page does not accept that request."}.get(
            code, "Something went wrong on our side. Please try again.")
        if request.path.startswith("/api/"):
            return jsonify(success=False, message=message), code
        return render_template("error.html", code=code, message=message), code


# Hosts like Vercel / gunicorn look for this module-level `app`.
app = create_app()


if __name__ == "__main__":
    app.run(
        host="127.0.0.1",
        port=int(os.environ.get("PORT", "5000")),
        debug=os.environ.get("FLASK_DEBUG") == "1",
    )
