# Auth fix - modified / new files
Modified: app.py, templates/login.html, templates/register.html, templates/base.html,
          static/js/register.js, static/css/style.css, README.md
New:      static/js/password_toggle.js, reset_password.py, tests/test_auth.py, CHANGES_AUTH_FIX.md
Database: no schema change (users.role CHECK already allows labor/employee/admin).
New env var: ADMIN_REGISTRATION_CODE (required to allow Admin sign-up).
