# Shift, Leave, and Optional Attendance Portal — Foundation Design

**Date:** 2026-12-28  
**Project Root:** `C:\Users\NOC-IT\.gemini\antigravity\scratch\shift_leave_portal`  
**Status:** Approved

## 1. Intent & Scope
Build the bare-minimum **Django 5.2 (LTS) + Oracle Autonomous Database Free Tier (`oracledb`)** foundation for a company Shift, Leave, and Optional Attendance Portal. Only the listed models, role-based access controls, forms, business rules, Oracle `.env` setup, and minimal unstyled functional templates are included in this step. Styling, themes, dashboards, sample employee data, DRF, JS frameworks, payroll, quotas, notifications, and strict attendance tracking are excluded.

## 2. Approach Chosen
- **Chosen — Approach 1 (2-app split: `accounts` + `portal`):**
  - `accounts`: Custom `User` model (`ADMIN` / `EMPLOYEE`), built-in login/logout, role decorators (`@admin_required`, `@employee_required`), and Django admin user setup.
  - `portal`: All domain models (`Shift`, `HolidayFile`, `Holiday`, `Attendance`, `CRRequest`, `CRRedemption`, `LeaveRequest`), Django forms, role-separated views (`views_employee.py`, `views_admin.py`, `views_holidays.py`), bare-minimum unstyled templates, and automatic shift-seeding data migration.
- **Rejected — Approach 2 (4-app split):** Unnecessary cross-app foreign keys and migration ordering friction given the tight coupling between Attendance, Holiday, CRRequest, and CRRedemption.

## 3. Tech Stack & Oracle Autonomous DB Constraints
- **Runtime:** Python 3.14.10, `Django>=5.2,<6.0`, `oracledb` (thin mode — no Instant Client required), `python-dotenv`, `tzdata`.
- **Database (`config/settings.py`):** Strictly `django.db.backends.oracle` configured via environment variables / `.env` (never hardcoded), supporting both **mTLS wallet** (`ORACLE_CONFIG_DIR`, `ORACLE_WALLET_LOCATION`, `ORACLE_WALLET_PASSWORD`) and **TLS walletless** (`ORACLE_DSN` Easy Connect string) modes.
- **Local Test Settings (`config/settings_test.py`):** In-memory SQLite used *only* when running `python manage.py test --settings=config.settings_test`.
- **Oracle-specific safeguards:**
  - `HolidayFile.file_data` uses `BinaryField` (Oracle `BLOB`); list queries always `.defer("file_data")`.
  - Optional string fields (`admin_remark`, `credited_month`) use `blank=True, default=""` for Oracle empty-string/`NULL` compatibility.
  - Active-redemption and date-overlap exclusivity are enforced via `transaction.atomic()` + `select_for_update()` (no partial unique indexes).
  - All `employee` FKs and `CRRedemption.cr_request` / `HolidayFile.uploaded_by` / `Holiday.source_file` / `shift` FKs use `on_delete=models.PROTECT`.

## 4. Data Models & Business Rules

### `accounts.User` (extends `AbstractUser`, `AUTH_USER_MODEL = "accounts.User"`)
- Fields: `username`, `password` (PBKDF2 hashed), `role` (`ADMIN` | `EMPLOYEE`, default `EMPLOYEE`), `is_active`.
- Custom `UserManager`: `createsuperuser` defaults `role = ADMIN`.
- Accounts provisioned via `createsuperuser` and `/django-admin/`.

### `portal.Shift`
- Fields: `shift_code` (unique), `shift_name`, `in_time`, `out_time`.
- Seeded automatically by data migration `portal/migrations/0002_seed_shifts.py`:
  - `S1` Morning (`06:00`–`14:00`)
  - `S2` Day (`14:00`–`22:00`)
  - `S3` Night (`22:00`–`06:00`, crosses midnight)
  - `S4` General (`09:00`–`17:00`)

### `portal.HolidayFile`
- Fields: `file_name`, `uploaded_by` (`FK User`, `PROTECT`), `uploaded_at`, `file_data` (`BinaryField` / Oracle `BLOB`).
- Upload validation: `.pdf` extension, `%PDF-` header, size <= `MAX_HOLIDAY_PDF_MB` (default `10`).

### `portal.Holiday`
- Fields: `holiday_date` (unique), `holiday_name`, `source_file` (`FK HolidayFile`, `PROTECT`).
- Admin uploads PDF and manually adds/confirms holidays linked to `source_file`. Delete allowed only when no `CRRequest` references `holiday_date`.

### `portal.Attendance`
- Fields: `employee` (`FK User`, `PROTECT`), `att_date`, `shift` (`FK Shift`, `PROTECT`), `in_time`, `out_time`, `status` (`PRESENT`), `marked_at`.
- Constraint: `UniqueConstraint(fields=["employee", "att_date"], name="uq_att_emp_date")`.
- Selectable dates: `today - 4 days <= att_date <= today` (5 calendar dates total). Future dates and >4 days back rejected. `in_time`/`out_time` auto-copied from `shift`. Optional, no admin approval, never blocked by leaves/redemptions.

### `portal.CRRequest`
- Fields: `employee`, `holiday_date`, `holiday_month` (`YYYY-MM`), `shift`, `status` (`PENDING` | `CREDITED` | `REDEEMED` | `REJECTED`), `credited_month`, `admin_remark`, `decided_at`, `created_at`.
- Constraint: `UniqueConstraint(fields=["employee", "holiday_date"], name="uq_cr_emp_hol_date")`.
- Requires `holiday_date` in `Holiday` and `Attendance(status="PRESENT")` on that date. Admin approves (`CREDITED`, `credited_month = holiday_month`) or rejects (`REJECTED`).

### `portal.CRRedemption`
- Fields: `employee`, `cr_request`, `redeem_month`, `from_date`, `to_date`, `status` (`PENDING` | `REDEEMED` | `REJECTED`), `admin_remark`, `decided_at`, `created_at`.
- 1 CR = 1 day (`from_date == to_date`), `from_date > cr_request.holiday_date`, no overlap with active redemptions or leaves.
- Admin Approve moves BOTH `CRRedemption` and `CRRequest` to `REDEEMED`. Admin Reject sets `CRRedemption` to `REJECTED` and leaves `CRRequest` as `CREDITED`.

### `portal.LeaveRequest`
- Fields: `employee`, `leave_type` (`CL` | `PAID_LEAVE` | `MEDICAL_LEAVE`), `from_date`, `to_date`, `status` (`PENDING` | `APPROVED` | `REJECTED`), `admin_remark`, `decided_at`, `created_at`.
- `to_date >= from_date` (past/present/future dates allowed). Cannot overlap active leaves or redemptions; allowed on/across declared holidays. Admin approves or rejects with remark.
