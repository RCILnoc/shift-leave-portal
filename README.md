# MPLS NOC AMS — Shift, Leave, Night Allowance & Optional Attendance Portal

Production-ready Django 5.2 (LTS) enterprise portal with 100% offline UI assets, Waitress/Gunicorn + WhiteNoise static serving, dual SQLite (WAL) / Oracle Autonomous DB support, interactive Employee & Admin calendars, Night Shift Allowance workflow, and branded PDF/Excel reporting.

## Features
- **Custom User Model & Strict RBAC (`ADMIN` / `EMPLOYEE`):** PBKDF2 password hashing, brute-force login throttling, and strict role isolation across all routes.
- **4 Predefined 8-Hour Shifts** (seeded via migration):
  - `S1 Morning`: `06:00–14:00`
  - `S2 Day`: `14:00–22:00`
  - `S3 Night`: `22:00–06:00` (crosses midnight — eligible for Night Allowance)
  - `S4 General`: `09:00–17:00`
- **Optional Self-Marked Attendance:** Employees mark `PRESENT` for today or up to 4 days back (no future dates, auto-copied shift times, no admin approval). Admins can mark attendance for any date inside Django Admin without manual in/out entry.
- **Night Shift Allowance (`S3 Night`):** Employees who work `S3 Night` become eligible to apply (single or bulk) for Night Allowance; Admins review, approve/reject with remarks.
- **Holiday Calendar & Compensatory Leave (CR):** Admin uploads 1-year holiday PDF and confirms holiday dates. Working on a holiday unlocks CR application (`PENDING → CREDITED → REDEEMED / REJECTED`) and 1-day CR Redemption.
- **Leave Requests:** Single-day or multi-day `CL`, `Paid Leave`, or `Medical Leave` with live day calculation and Admin approval.
- **Interactive Monthly Calendar (`/calendar/`):** Employee personal calendar + Admin Team Overview across all employees with Shift filter and clickable Day Details roster.
- **Separate Reports & Exports (`/admin-portal/exports/`):** Filter by Employee, Shift, Status, Leave Type, and Date Range; view paginated tables and download complete or per-section **PDF** and **Excel (`.xlsx`)** reports (All-Employee Consolidated Summary, Attendance & Shift, CR Requests, CR Redemptions, Leave Requests, Night Allowances).
- **Modernized Django Admin (`/django-admin/`):** 100% offline enterprise theme, live 3×2 KPI Control Center, Light/Dark mode, colored badges, and transactional bulk actions.
- **Guided User-Friendly UX:** Live sidebar pending/eligibility badges, `? Quick Help` glossary modal, clickable shift cards, and destructive action confirmation prompts.

---

## Local Development Setup
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver 127.0.0.1:8000
```

---

## Production Deployment

### 1. Configure `.env`
Copy `.env.example` to `.env` and set production values:
```powershell
Copy-Item .env.example .env
python -c "import secrets; print(secrets.token_urlsafe(50))"
```
Set:
- `DJANGO_DEBUG=False`
- `DJANGO_SECRET_KEY=<generated-50+-char-key>`
- `DJANGO_ALLOWED_HOSTS=your-domain-or-lan-ip`
- `DJANGO_CSRF_TRUSTED_ORIGINS=https://your-domain` (or `http://your-lan-ip:8000` for HTTP-only LAN)
- `DJANGO_USE_HTTPS=True` (set `False` only on HTTP-only internal LAN)
- `DB_ENGINE=sqlite` (WAL mode enabled automatically) **or** `DB_ENGINE=oracle` with `ORACLE_USER`, `ORACLE_PASSWORD`, `ORACLE_DSN`, and wallet paths (`pip install oracledb`).

### 2. Migrate, Collect Static Files & Verify Deployment Security
```powershell
python manage.py migrate
python manage.py collectstatic --noinput
python manage.py createsuperuser
python manage.py check --deploy
```

### 3. Start Production WSGI Server
- **Windows Server (Waitress):**
  ```powershell
  .\.venv\Scripts\python.exe run_production.py
  ```
- **Linux Server (Gunicorn):**
  ```bash
  pip install gunicorn
  gunicorn config.wsgi:application --bind 0.0.0.0:8000 --workers 4
  ```

### Backups & Logs
- Application logs rotate automatically at `logs/portal.log` (5 MB × 5 backups).
- For SQLite deployments, back up `db.sqlite3` periodically (e.g., via SQLite `.backup` command).

---

## Automated Verification
```powershell
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test -v 2
```
