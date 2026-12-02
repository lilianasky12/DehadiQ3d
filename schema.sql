-- DehadiQ database schema (SQLite).
-- Created automatically the first time the app runs.

CREATE TABLE IF NOT EXISTS users (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    name             TEXT    NOT NULL,
    email            TEXT    NOT NULL UNIQUE COLLATE NOCASE,
    password         TEXT    NOT NULL,                       -- hashed, never plain text
    role             TEXT    NOT NULL CHECK (role IN ('labor', 'employee', 'admin')),
    cnic             TEXT    NOT NULL UNIQUE,                -- 13 digits, no dashes
    phone            TEXT    NOT NULL UNIQUE,                -- 03XXXXXXXXX
    phone_verified   INTEGER NOT NULL DEFAULT 0,             -- 1 after the SMS code is confirmed
    skill            TEXT    NOT NULL,
    experience_years INTEGER NOT NULL DEFAULT 0,
    area             TEXT    NOT NULL,
    latitude         REAL,
    longitude        REAL,
    availability     TEXT    NOT NULL DEFAULT 'available'
                             CHECK (availability IN ('available', 'unavailable')),
    created_at       TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_users_role_availability ON users (role, availability);
CREATE INDEX IF NOT EXISTS idx_users_skill             ON users (skill);

-- One active phone-verification code per user (only a keyed hash is stored).
CREATE TABLE IF NOT EXISTS phone_otps (
    user_id    INTEGER PRIMARY KEY REFERENCES users (id) ON DELETE CASCADE,
    otp_hash   TEXT    NOT NULL,
    expires_at INTEGER NOT NULL,
    attempts   INTEGER NOT NULL DEFAULT 0,
    created_at INTEGER NOT NULL
);


-- Jobs posted by verified employer/admin/employee accounts.
CREATE TABLE IF NOT EXISTS jobs (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    employer_id      INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title            TEXT NOT NULL,
    category         TEXT NOT NULL,
    description      TEXT NOT NULL,
    location         TEXT NOT NULL,
    work_date        TEXT,
    workers_required INTEGER NOT NULL DEFAULT 1,
    daily_wage       INTEGER,
    working_hours    TEXT,
    image_filename   TEXT,
    voice_filename   TEXT,
    status           TEXT NOT NULL DEFAULT 'open' CHECK(status IN ('open','closed','completed')),
    created_at       TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_jobs_status_category ON jobs(status, category);
CREATE INDEX IF NOT EXISTS idx_jobs_employer ON jobs(employer_id);

-- A worker can apply once to each job.
CREATE TABLE IF NOT EXISTS job_applications (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id      INTEGER NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
    worker_id   INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    status      TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','accepted','rejected','withdrawn')),
    applied_at  TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(job_id, worker_id)
);
CREATE INDEX IF NOT EXISTS idx_applications_worker ON job_applications(worker_id);
CREATE INDEX IF NOT EXISTS idx_applications_job ON job_applications(job_id);


-- Phase 3 attendance records
CREATE TABLE IF NOT EXISTS attendance (id INTEGER PRIMARY KEY AUTOINCREMENT, application_id INTEGER NOT NULL UNIQUE REFERENCES job_applications(id) ON DELETE CASCADE, check_in TEXT, check_out TEXT, regular_hours REAL NOT NULL DEFAULT 0, overtime_hours REAL NOT NULL DEFAULT 0, status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','checked_in','submitted','verified')), employer_note TEXT, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE INDEX IF NOT EXISTS idx_attendance_status ON attendance(status);


-- Phase 4-7: wage estimates, location updates, IVR logs, payments and disputes
CREATE TABLE IF NOT EXISTS wage_estimates (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER REFERENCES users(id) ON DELETE SET NULL, category TEXT NOT NULL, area TEXT NOT NULL, experience_years INTEGER NOT NULL DEFAULT 0, estimated_min INTEGER NOT NULL, estimated_max INTEGER NOT NULL, basis TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS ivr_requests (id INTEGER PRIMARY KEY AUTOINCREMENT, application_id INTEGER NOT NULL REFERENCES job_applications(id) ON DELETE CASCADE, worker_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, phone TEXT NOT NULL, response TEXT NOT NULL CHECK(response IN ('pending','accepted','declined','no_response')), channel TEXT NOT NULL DEFAULT 'demo', created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS payments (id INTEGER PRIMARY KEY AUTOINCREMENT, attendance_id INTEGER NOT NULL UNIQUE REFERENCES attendance(id) ON DELETE CASCADE, employer_id INTEGER NOT NULL REFERENCES users(id), worker_id INTEGER NOT NULL REFERENCES users(id), amount INTEGER NOT NULL CHECK(amount > 0), overtime_amount INTEGER NOT NULL DEFAULT 0, status TEXT NOT NULL DEFAULT 'recorded' CHECK(status IN ('recorded','paid','cancelled')), payment_method TEXT NOT NULL DEFAULT 'cash', reference TEXT, paid_at TEXT, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS disputes (id INTEGER PRIMARY KEY AUTOINCREMENT, payment_id INTEGER NOT NULL REFERENCES payments(id) ON DELETE CASCADE, raised_by INTEGER NOT NULL REFERENCES users(id), reason TEXT NOT NULL, details TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'open' CHECK(status IN ('open','under_review','resolved','rejected')), resolution TEXT, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS notifications (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, message TEXT NOT NULL, is_read INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE INDEX IF NOT EXISTS idx_payments_worker ON payments(worker_id);
CREATE INDEX IF NOT EXISTS idx_disputes_status ON disputes(status);
CREATE INDEX IF NOT EXISTS idx_notifications_user ON notifications(user_id,is_read);
