# DehadiQ Phase 2 — Backend & Database Workflows

## Implemented in this update
- SQLite schema now creates `jobs` and `job_applications` tables automatically on app startup.
- Employer/Employee and Admin accounts can publish validated jobs to the database.
- Optional job image uploads are stored under `static/uploads/jobs/` with generated filenames.
- Jobs directory now reads published open jobs from the database.
- Registered, phone-verified and available labor accounts appear in Find Workers.
- Worker profile pages read registered worker data; phone and CNIC are not publicly displayed.
- Labor accounts can apply to an open job; duplicate applications are blocked by a database unique constraint.
- Labor dashboard shows matching open jobs and the worker's application statuses.
- Employer/Admin dashboard shows that account's posted-job and application counts.
- Public registration now offers Labor and Employer/Employee roles only. Admin accounts are created locally with `python create_admin.py`.

## Still not implemented / external dependencies
- The agreed MySQL + XAMPP migration. This build continues to use SQLite so the current project remains runnable without a MySQL server.
- Real SMS gateway; OTP remains development/demo output in terminal and browser.
- Uploading and storing voice recordings. The microphone control is a browser preview only.
- Employer review/accept/reject of applications, worker contact workflow, job editing/closing.
- Real GPS/map-based job coordinates, IVR calling, wage-prediction model, attendance, overtime, payment gateway and dispute workflow.
- Production CSRF protection, rate limiting, malware scanning for uploads, HTTPS deployment configuration and full security review.

## Run
1. Install Python 3.10+.
2. `python -m venv .venv`
3. Activate the environment.
4. `pip install -r requirements.txt`
5. `python create_admin.py` to create the first administrator from a trusted local terminal.
6. `python app.py`
7. Open `http://127.0.0.1:5000`.

Existing SQLite databases are retained. New tables are added automatically when the app starts; existing users are not deleted.
