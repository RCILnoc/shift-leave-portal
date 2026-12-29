# Shift, Leave, and Optional Attendance Portal (Foundation)

Bare-minimum functional Django 5.x + local SQLite (`db.sqlite3`) foundation for a company Shift, Leave, and Optional Attendance Portal running on a local server.

## Included Scope
- **Custom `User` model** (`accounts.User`) with `ADMIN` and `EMPLOYEE` roles, PBKDF2 password hashing, Django built-in login/logout, and strict role-based access control.
- **4 predefined 8-hour shifts** seeded automatically by migration (`portal/migrations/0002_seed_shifts.py`):
  - `S1` Morning (`06:00–14:00`)
  - `S2` Day (`14:00–22:00`)
  - `S3` Night (`22:00–06:00`, crosses midnight)
  - `S4` General (`09:00–17:00`)
- **Optional self-marked attendance** (today + last 4 days = 5 calendar dates; no future dates; auto-copied shift in/out times; no admin approval, no late/absent penalties, never blocked by leaves).
- **Holiday calendar**: Admin uploads the 1-year company holiday PDF (stored in SQLite `BLOB` `HolidayFile.file_data`) and adds/confirms holiday dates; Employees and Admins can view holidays and download the PDF.
- **Compensatory Leave (CR)**: Marking `PRESENT` on a declared holiday makes an employee eligible to apply for CR. Admin approves (`CREDITED` against the holiday's month) or rejects (`REJECTED`). Employees redeem a credited CR by selecting which credited month is used; Admin approves (transitioning both `CRRedemption` and `CRRequest` to `REDEEMED`) or rejects (`REJECTED`, leaving the CR `CREDITED`).
- **Leave requests**: Single-day or multi-day `CL`, `Paid Leave`, or `Medical Leave` with Admin approval/rejection and remarks.
- **Minimal unstyled HTML5 templates** ready for styling in the next step. No sample user data, no DRF, no JS frameworks.

---

## Prerequisites
- Python 3.10+ (verified on Python 3.14.10)
- No external or online database server required — uses local SQLite (`db.sqlite3`) with `WAL` journal mode, `synchronous=NORMAL`, `PRAGMA foreign_keys=ON`, and `timeout=20`.

---

## Local Server Setup

### 1. Create Virtual Environment & Install Dependencies
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. Optional Environment Configuration (`.env`)
Defaults work out of the box for local development. To customize secret key, allowed hosts (for LAN access), timezone, or SQLite file path, copy `.env.example` to `.env`:
```powershell
Copy-Item .env.example .env
```
Key variables:
- `DJANGO_SECRET_KEY`: set a long random secret on your local server.
- `DJANGO_DEBUG`: `True` for local dev (`False` when serving behind a production WSGI server).
- `DJANGO_ALLOWED_HOSTS`: comma-separated hostnames/IPs (e.g., `localhost,127.0.0.1,192.168.1.50`).
- `DJANGO_TIME_ZONE`: defaults to `Asia/Kolkata`.
- `SQLITE_DB_PATH`: optional custom path for the SQLite file (defaults to `db.sqlite3` in the project root).
- `MAX_HOLIDAY_PDF_MB`: max upload size for holiday PDFs (default `10`).

### 3. Run Migrations (Seeds S1–S4 Shifts Automatically)
```powershell
python manage.py migrate
```
Running `migrate` creates `db.sqlite3`, applies all tables/constraints, and automatically runs `portal/migrations/0002_seed_shifts.py` to seed the 4 predefined shifts (`S1`–`S4`). No sample employee accounts are created.

### 4. Create Initial Admin & Start the Local Server
Create your initial Admin account (`createsuperuser` automatically sets `role = ADMIN`):
```powershell
python manage.py createsuperuser
```
Start on localhost only:
```powershell
python manage.py runserver 127.0.0.1:8000
```
Or bind to your local network (after adding your server's LAN IP to `DJANGO_ALLOWED_HOSTS` in `.env`):
```powershell
python manage.py runserver 0.0.0.0:8000
```
- Portal login: `http://127.0.0.1:8000/login/`
- Django Admin (create additional `ADMIN` or `EMPLOYEE` users, deactivate departed users via `is_active = False`): `http://127.0.0.1:8000/django-admin/`

### Backups
Back up `db.sqlite3` (or your configured `SQLITE_DB_PATH`) periodically on your local server. Because SQLite runs in `WAL` mode, stop the server first or use SQLite's online backup API (or include `-wal`/`-shm` sidecars after a checkpoint) so backups are consistent. `db.sqlite3` and its WAL sidecars are excluded from git via `.gitignore`.

---

## Running Automated Tests
Django automatically runs tests against an isolated in-memory SQLite database without touching `db.sqlite3`:
```powershell
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test -v 2
```
