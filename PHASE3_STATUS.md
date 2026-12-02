# Phase 3 — Application Decisions and Attendance

## Technology kept unchanged
Python + Flask, HTML/Jinja, CSS, JavaScript and SQLite are retained exactly as in the supplied ZIP. No framework or language migration was made.

## Added
- Employer/Admin can review applications for their own jobs and accept/reject pending applicants.
- Acceptance creates an attendance record.
- Accepted workers can check in and check out.
- Working duration, regular hours and overtime are calculated. Scheduled hours are read from the job working-hours text when numeric; otherwise 8 hours is assumed.
- Employer/Admin can verify submitted attendance and add a note.
- Access is restricted by account role and job ownership.

## Limitations
Check-in/out uses server time, not GPS verification. Hours and overtime are estimates awaiting employer verification. This phase does not include GPS proof, IVR, SMS gateway, AI wage prediction, payments or dispute handling. Existing SQLite records are retained; attendance table is created automatically.

## Run
Extract ZIP, open `DehadiQ_Python` folder in VS Code, then run:
`python -m venv .venv`
`.venv\Scripts\activate`
`pip install -r requirements.txt`
`python create_admin.py` (first admin only)
`python app.py`
Open `http://127.0.0.1:5000`.
