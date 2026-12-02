# DehadiQ – AI-Based Daily Wage Labor Management System for Pakistan

## What's new (3D office, Urdu, fixed demo logins)
- **Home page = 3D office** (`templates/office.html`, `static/js/office3d.js`, `static/css/office3d.css`): a worker walks through
  Reception -> Employers -> Workers -> Jobs -> Attendance -> Payments -> Insights as you scroll. Each desk opens its panel with
  live data from `/api/dept/<name>` (only your own records; public totals for everyone). The menu / dock jump straight to a desk.
  The original page is still at `/classic`. Needs internet for Three.js/GSAP (cdnjs); without WebGL it shows plain cards.
- **Real character:** drop a rigged `actor.glb` (clips named Walk/Idle) in `static/models/` - it replaces the built-in worker automatically.
- **Urdu / English:** button in every page header (cookie `dq_lang`). Add translations in `i18n.py` (`UR` dictionary) - no template edits.
- **Fixed demo logins** (shown on the login page; recreated/repaired on every start, plus a few sample jobs):
  `worker@dehadiq.pk / Worker@123`, `employer@dehadiq.pk / Employer@123`, `admin@dehadiq.pk / Admin@12345`.
  **Set `DEMO_ACCOUNTS=0` before a real launch** (the admin password is public).
- Tests: `python -m unittest discover tests -v`

## Technology (kept from the supplied project)
- Frontend: HTML5, CSS3, JavaScript
- Backend: Python Flask
- Database: SQLite
- Editor: VS Code

No Django, React, Node.js, PostgreSQL, MySQL or XAMPP migration is included.

## Run on Windows
1. Install Python 3.10 or newer.
2. Extract this ZIP to a normal folder (do not run it from inside the ZIP).
3. Open the `DehadiQ_Python` folder in VS Code.
4. Open Terminal in that folder.
5. Run:
   ```bash
   python -m venv .venv
   .venv\\Scripts\\activate
   python -m pip install -r requirements.txt
   python app.py
   ```
6. Open `http://127.0.0.1:5000` in your browser.

The SQLite database is created automatically at `instance/dehadiq.db` on first run. Existing databases are preserved; new tables and the optional job voice-file column are added without deleting existing records.

## Admin account
Run `python create_admin.py` from this folder and follow its prompts to create an admin account. Admin accounts are not created through public registration.

## Included phases
- Phase 1: Website frontend and core pages.
- Phase 2: SQLite registration, jobs, applications, worker search and matching API.
- Phase 3: Application decisions, attendance, work-hour/overtime calculation and employer verification.
- Phase 4: Rule-based indicative wage estimator.
- Phase 5: Browser GPS location updates, nearby matching, demo IVR offer workflow and notifications.
- Phase 6: Payment ledger and payment status tracking.
- Phase 7: Payment disputes and admin reports.

See `PHASE1_STATUS.md` through `PHASE4_7_STATUS.md` for details and limitations.

## Demo vs. real integrations
The project is a working academic prototype, not a production financial/telephony service. OTP is demo-only; IVR does not place a real phone call; payment entries do not transfer money; GPS is browser-provided and is not tamper-proof; wage estimates are rule-based rather than trained ML. Configure real providers and complete a security review before public deployment.

## Deploying to Vercel (demo)
Set these Environment Variables in the Vercel dashboard:
- `SECRET_KEY` (required) - a long random string
- `DEV_SHOW_OTP` - `1` shows the OTP on screen (demo only); `0` once real SMS is connected
- `ADMIN_NAME`, `ADMIN_EMAIL`, `ADMIN_CNIC`, `ADMIN_PHONE`, `ADMIN_AREA`, `ADMIN_PASSWORD` - creates the admin automatically
Vercel only allows writing to /tmp, so the SQLite database and uploads are TEMPORARY there (they reset). For permanent data use a host with a persistent disk (Render, Railway, PythonAnywhere) or move to a hosted database.

## Auth update (password eye, login robustness, roles)
- Eye icon on every password field (`static/js/password_toggle.js`, loaded from `base.html`).
- Public registration roles are exactly **Labor, Admin, Employee**. Choosing Admin requires the secret
  `ADMIN_REGISTRATION_CODE` (set it as a server environment variable; if unset, Admin sign-up is disabled).
- Passwords cannot start/end with spaces or hidden characters; login tolerates paste artefacts (trailing space/newline, NBSP, zero-width).
- `python reset_password.py` sets a new password for an existing account (e.g. one created with an accidental trailing space).
- Tests: `python -m unittest tests.test_auth -v`

## IMPORTANT: data on Vercel
This build still uses SQLite. On Vercel the database lives in /tmp and is wiped on cold starts and is not shared
between serverless instances, so accounts can "disappear" and a correct password then looks like a login failure.
Use a persistent host (or the MySQL migration) before relying on it.
