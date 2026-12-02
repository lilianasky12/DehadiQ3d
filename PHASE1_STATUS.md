# DehadiQ — Phase 1 Frontend Status

## Included in this ZIP

- Updated responsive homepage with About, Services, Categories and How It Works sections
- Login and Registration pages from the existing project
- Find Workers directory with name/location, skill and experience filters
- Worker profile preview page
- Jobs directory with search and category filters
- Post a Job form for Admin/Employee accounts
- Post a Job form validation, image preview, optional browser voice recording preview
- Improved Admin/Employee quick-access dashboard tiles
- Labor dashboard link to the jobs directory
- Windows startup helper (`start_dehadiq.bat`)

## Demo-only parts

- Worker directory profiles and job listings are fictional sample data, clearly labelled as demo data.
- Post a Job accepts and validates the form but does not save a job.
- Image preview and voice recording preview remain in the browser and are not uploaded or stored.
- Job applications, hiring, messaging, payments, attendance, overtime, disputes and AI wage prediction are not implemented in this phase.

## Existing technical foundation preserved

- Frontend: HTML, CSS, JavaScript
- Backend: Python Flask
- Database: SQLite (`instance/dehadiq.db` created when the app runs)
- The database schema and existing authentication/OTP flow have not been migrated to MySQL in this update.

## Run on Windows

1. Install Python 3.10 or newer.
2. Extract the ZIP.
3. Open the `DehadiQ_Python` folder.
4. Double-click `start_dehadiq.bat` (or run it from Command Prompt).
5. Open `http://127.0.0.1:5000`.

The first run needs an internet connection to install the Python packages listed in `requirements.txt`. Browser microphone access is needed to test voice recording; localhost is treated as a secure context by modern browsers.
