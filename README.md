# Shift, Leave, and Optional Attendance Portal (Foundation)

Bare-minimum functional Django 5.x + Oracle Autonomous Database Free Tier (`oracledb`) foundation for a company Shift, Leave, and Optional Attendance Portal.

## Included Scope
- **Custom `User` model** (`accounts.User`) with `ADMIN` and `EMPLOYEE` roles, PBKDF2 password hashing, Django built-in login/logout, and strict role-based access control.
- **4 predefined 8-hour shifts** seeded automatically by migration (`portal/migrations/0002_seed_shifts.py`):
  - `S1` Morning (`06:00–14:00`)
  - `S2` Day (`14:00–22:00`)
  - `S3` Night (`22:00–06:00`, crosses midnight)
  - `S4` General (`09:00–17:00`)
- **Optional self-marked attendance** (today + last 4 days = 5 calendar dates; no future dates; auto-copied shift in/out times; no admin approval, no late/absent penalties, never blocked by leaves).
- **Holiday calendar**: Admin uploads the 1-year company holiday PDF (stored in Oracle `BLOB` `HolidayFile.file_data`) and adds/confirms holiday dates; Employees and Admins can view holidays and download the PDF.
- **Compensatory Leave (CR)**: Marking `PRESENT` on a declared holiday makes an employee eligible to apply for CR. Admin approves (`CREDITED` against the holiday's month) or rejects (`REJECTED`). Employees redeem a credited CR by selecting which credited month is used; Admin approves (transitioning both `CRRedemption` and `CRRequest` to `REDEEMED`) or rejects (`REJECTED`, leaving the CR `CREDITED`).
- **Leave requests**: Single-day or multi-day `CL`, `Paid Leave`, or `Medical Leave` with Admin approval/rejection and remarks.
- **Minimal unstyled HTML5 templates** ready for styling in the next step. No sample user data, no DRF, no JS frameworks.

---

## Prerequisites
- Python 3.10+ (verified on Python 3.14.10)
- Oracle Autonomous Database Free Tier instance (19c / 23ai) — `oracledb` thin mode requires **no Oracle Instant Client** installation.

---

## Setup Instructions

### 1. Create Virtual Environment & Install Dependencies
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. Configure Oracle Autonomous Database Free Tier (`.env`)
Copy `.env.example` to `.env` and fill in your credentials (never commit `.env` or wallet files):

```powershell
Copy-Item .env.example .env
```

`config/settings.py` configures `django.db.backends.oracle` via `oracledb` thin mode and supports **both** Oracle Autonomous DB connection modes:

#### Option A: mTLS Wallet Mode (Default on Oracle Autonomous DB)
1. Download the Instance Wallet `.zip` from Oracle Cloud Console (**Autonomous Database → Database Connection → Download Wallet**) and extract it to a secure folder outside version control (e.g., `C:\oracle\wallet\mydb`).
2. Inspect `tnsnames.ora` inside the extracted folder and pick a TNS alias (e.g., `mydb_tp` or `mydb_high`).
3. Set in `.env`:
   ```env
   DJANGO_SECRET_KEY=<long-random-secret>
   DJANGO_DEBUG=False
   DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1
   DJANGO_TIME_ZONE=Asia/Kolkata

   ORACLE_USER=ADMIN
   ORACLE_PASSWORD=<your-db-password>
   ORACLE_DSN=mydb_tp
   ORACLE_CONFIG_DIR=C:/oracle/wallet/mydb
   ORACLE_WALLET_LOCATION=C:/oracle/wallet/mydb
   ORACLE_WALLET_PASSWORD=<wallet-download-password>

   MAX_HOLIDAY_PDF_MB=10
   ```

#### Option B: TLS Walletless Mode (One-way TLS)
1. Enable TLS (no wallet required) in Oracle Cloud Console and add your client IP to the database Access Control List (ACL).
2. Copy a TLS connection string from **Database Connection → Connection Strings** (e.g., the `tcps` descriptor for `tp` or `high`).
3. Set `ORACLE_DSN` to that connection string and leave the three wallet variables blank in `.env`:
   ```env
   ORACLE_USER=ADMIN
   ORACLE_PASSWORD=<your-db-password>
   ORACLE_DSN=(description=(retry_count=20)(retry_delay=3)(address=(protocol=tcps)(port=1522)(host=<your-host>.adb.<region>.oraclecloudapps.com))(connect_data=(service_name=<your-service>_tp.adb.oraclecloud.com))(security=(ssl_server_dn_match=yes)))
   ORACLE_CONFIG_DIR=
   ORACLE_WALLET_LOCATION=
   ORACLE_WALLET_PASSWORD=
   ```

### 3. Run Migrations (Seeds S1–S4 Shifts Automatically)
```powershell
python manage.py migrate
```
Running `migrate` creates all tables/constraints and automatically runs `portal/migrations/0002_seed_shifts.py` to seed the 4 predefined shifts (`S1`–`S4`). No sample employee accounts are created.

### 4. Provision Initial Admin & Employee Accounts
Create the first Admin user (`createsuperuser` automatically sets `role = ADMIN`):
```powershell
python manage.py createsuperuser
```
Start the server:
```powershell
python manage.py runserver
```
- Portal login: `http://127.0.0.1:8000/login/`
- Django Admin (create additional `ADMIN` or `EMPLOYEE` users, deactivate departed users via `is_active = False`): `http://127.0.0.1:8000/django-admin/`

---

## Local Preview Without Oracle (SQLite)
To inspect and test the portal locally before connecting Oracle Autonomous Database, use `config.settings_local` (writes to a local, gitignored `db.sqlite3` while keeping `config/settings.py` strictly Oracle-only):

```powershell
.\.venv\Scripts\python.exe manage.py migrate --settings=config.settings_local
.\.venv\Scripts\python.exe manage.py createsuperuser --settings=config.settings_local
.\.venv\Scripts\python.exe manage.py runserver --settings=config.settings_local
```

When ready to connect Oracle Autonomous Database Free Tier, fill in `.env` and run `manage.py migrate` / `manage.py runserver` **without** `--settings=config.settings_local`.

---

## Running Automated Tests Locally (No Live Oracle Credentials Required)
A dedicated `config/settings_test.py` (in-memory SQLite) is provided strictly for running the automated test suite locally:
```powershell
python manage.py check --settings=config.settings_test
python manage.py makemigrations --check --dry-run --settings=config.settings_test
python manage.py test --settings=config.settings_test -v 2
```
