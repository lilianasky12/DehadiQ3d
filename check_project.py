"""Offline structural checks for the DehadiQ source package."""
import ast
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent
for filename in ("app.py", "db.py", "validators.py", "create_admin.py"):
    ast.parse((ROOT / filename).read_text(encoding="utf-8"), filename=filename)

conn = sqlite3.connect(":memory:")
conn.executescript((ROOT / "schema.sql").read_text(encoding="utf-8"))
tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
required = {"users", "jobs", "job_applications", "attendance", "wage_estimates", "ivr_requests", "payments", "disputes", "notifications"}
missing = required - tables
if missing:
    raise SystemExit("Missing database tables: " + ", ".join(sorted(missing)))
print("PASS: Python syntax and SQLite schema checks completed.")
print("Note: install requirements.txt and run the Flask app for an actual runtime test.")
