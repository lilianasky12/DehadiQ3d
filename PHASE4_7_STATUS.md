# DehadiQ – Remaining Phases (Phase 4–7)

This build extends the existing Python Flask + HTML/CSS/JavaScript + SQLite project. No framework or database migration was made.

## Phase 4 – Smart wage estimate
- Added `/wage-estimator` with trade, area and experience inputs.
- Returns an indicative PKR range and stores each estimate in SQLite.
- The current calculation is an explainable rule-based prototype. It is NOT a trained machine-learning model and does NOT use a live market-price feed. A real AI model needs a verified local wage dataset and model evaluation.

## Phase 5 – Location matching and IVR workflow
- Workers can share/update their browser GPS coordinates from the labor dashboard.
- Existing nearby-worker API ranks workers by Haversine distance and skill.
- Employers can send a demo voice/IVR offer; workers can accept or decline from their dashboard.
- Notifications are stored in SQLite.
- No real telephone call is placed. A telephony provider and its credentials are required for live IVR/SMS.

## Phase 6 – Wage and payment records
- Employer/employee can create a payment ledger entry after attendance is verified.
- Payment method can be cash, bank or mobile wallet; employer can mark a record as paid.
- The app records payment status only. It does NOT transfer money or connect to a bank/mobile-wallet gateway.

## Phase 7 – Dispute resolution and admin reports
- Workers/employers can raise disputes against a payment record.
- Admin can move a dispute to review, resolve it or reject it with a written note.
- Admin reports summarize users, jobs, applications, verified attendance, payment totals and open disputes.

## Existing functionality retained
- Public website, registration/login, demo phone OTP, worker directory, job posting, job applications, employer decisions, attendance check-in/out and employer attendance verification.
- Job image and recorded voice message are now uploaded with the job form.

## Important limitations before real deployment
- Demo OTP is displayed/printed; connect a Pakistani SMS provider before production.
- Live IVR needs a telephony provider.
- GPS depends on browser permission and secure context (localhost or HTTPS); it is not proof of physical presence and can be spoofed.
- Attendance uses server time; employer verification remains necessary.
- Wage estimate is indicative only; collect and validate local wage data before calling it AI/market prediction.
- Payment ledger is not a payment gateway.
- Add CSRF protection, stronger audit logging, rate limits, privacy/consent notices, backup/restore and security testing before public production use.
