<div align="center">

# Placement Portal V2

A full-stack Flask placement management platform with role-based workflows for **Admin**, **Company**, and **Student** users.

<p>
  <img alt="Python" src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white" />
  <img alt="Flask" src="https://img.shields.io/badge/Flask-Web%20App-000000?style=for-the-badge&logo=flask&logoColor=white" />
  <img alt="SQLite" src="https://img.shields.io/badge/SQLite-Database-003B57?style=for-the-badge&logo=sqlite&logoColor=white" />
  <img alt="Celery" src="https://img.shields.io/badge/Celery-Async%20Tasks-37814A?style=for-the-badge&logo=celery&logoColor=white" />
  <img alt="Redis" src="https://img.shields.io/badge/Redis-Cache%20%26%20Broker-DC382D?style=for-the-badge&logo=redis&logoColor=white" />
  <img alt="Bootstrap" src="https://img.shields.io/badge/Bootstrap-5.3-7952B3?style=for-the-badge&logo=bootstrap&logoColor=white" />
</p>

</div>

---

## Overview

Placement Portal V2 is designed to digitize campus placement operations:

- Students maintain profiles, upload resumes, browse approved drives, and apply online.
- Companies create/manage drives and process applications.
- Admins approve companies and drives, monitor activity, and manage users.
- Async background jobs handle reminders, reports, and CSV exports.

---

## Core Features

## Role-based access control
- `admin`: Manage students, companies, drives, and applications.
- `company`: Manage company profile and placement drives.
- `student`: Manage profile, apply to drives, and view history.

## Admin capabilities
- Dashboard metrics and recent applications.
- Approve/reject company registrations.
- Approve/reject placement drives.
- Activate/deactivate or blacklist users.
- CRUD-style operations for student/company records.

## Company capabilities
- Company profile management.
- Create/edit/close/delete drives.
- View applications per drive.
- Update applicant status (`applied`, `shortlisted`, `selected`, `rejected`).

## Student capabilities
- Student profile management and resume upload.
- View only approved + active drives.
- Eligibility checks before applying (CGPA, department, deadline, duplicate check).
- Application tracking + placement history.
- Async CSV export of personal application history.

## Async jobs (Celery)
- Daily deadline reminders.
- Monthly placement activity report.
- On-demand CSV export task.

## API support
Read-only role-aware API endpoints under `/api/*` with cache wrappers.

---

## Tech Stack

- Backend: Flask, Flask-Login, Flask-WTF, Flask-SQLAlchemy
- Database: SQLite (default: `mad2.db`)
- Async: Celery + Redis
- Caching: Flask-Caching (Redis with graceful fallback to in-memory cache)
- Mail: Flask-Mail
- Frontend: Jinja2 templates + Bootstrap 5 + Bootstrap Icons + custom CSS
- Charts/UI libs: Chart.js, Vue 3 (via CDN in base layout)
- Testing: Pytest with isolated in-memory DB fixtures

---

## Project Structure

```text
Placement_Portal_V2/
├── app.py                  # Flask app factory, extension setup, blueprint registration
├── config.py               # Environment-backed configuration
├── models.py               # SQLAlchemy models
├── celery_worker.py        # Celery worker/beat entrypoint
├── tasks.py                # Scheduled and async background jobs
├── routes/
│   ├── auth.py             # Authentication and registration flows
│   ├── admin.py            # Admin portal routes
│   ├── company.py          # Company portal routes
│   ├── student.py          # Student portal routes
│   └── api.py              # JSON API endpoints
├── templates/              # Jinja templates (base + role dashboards/pages)
├── static/
│   ├── css/style.css       # UI styling
│   ├── uploads/resumes/    # Student resume uploads
│   └── exports/            # Generated CSV exports
└── tests/                  # Pytest suite by module/role
```

---

## Data Model

- `User`: common auth entity with role + account status flags.
- `StudentProfile`: student-specific data, resume filename, academics.
- `CompanyProfile`: company details and approval state.
- `PlacementDrive`: drive/job metadata + eligibility + lifecycle status.
- `Application`: student-to-drive application with progression status.

> Unique constraint prevents duplicate applications for the same student-drive pair.

---

## Configuration

All configuration lives in `config.py` and can be overridden via environment variables.

| Variable | Purpose | Default |
|---|---|---|
| `SECRET_KEY` | Flask secret key | `mad2-secret-key-2026` |
| `REDIS_URL` | Redis cache URL | `redis://localhost:6379/0` |
| `CELERY_BROKER_URL` | Celery broker | `redis://localhost:6379/1` |
| `CELERY_RESULT_BACKEND` | Celery results backend | `redis://localhost:6379/2` |
| `MAIL_SERVER` | SMTP host | `localhost` |
| `MAIL_PORT` | SMTP port | `1025` |
| `MAIL_USE_TLS` | Enable TLS | `false` |
| `MAIL_USE_SSL` | Enable SSL | `false` |
| `MAIL_USERNAME` | SMTP username | `None` |
| `MAIL_PASSWORD` | SMTP password | `None` |
| `MAIL_DEFAULT_SENDER` | Outbound sender | `placement@institute.edu` |
| `GOOGLE_CHAT_WEBHOOK_URL` | Daily reminder webhook (optional) | empty |

---

## Local Setup

## 1) Clone and enter project
```bash
git clone <your-repo-url>
cd Placement_Portal_V2
```

## 2) Create and activate virtual environment
```bash
python3 -m venv .venv
source .venv/bin/activate
```

## 3) Install dependencies
If you already maintain a `requirements.txt`, install from it. Otherwise install the current dependencies used by this codebase:

```bash
pip install Flask Flask-SQLAlchemy Flask-Login Flask-WTF Flask-Mail Flask-Caching celery redis requests pytest
```

## 4) Start Redis
```bash
redis-server
```

## 5) Run Flask app
```bash
python app.py
```

App URL: `http://127.0.0.1:5000`

---

## Celery Worker and Scheduler

Run these in separate terminals (with the virtualenv active):

```bash
celery -A celery_worker.celery worker --loglevel=info
```

```bash
celery -A celery_worker.celery beat --loglevel=info
```

---

## Default Admin Seed

On first startup, `create_app()` seeds an admin user if one does not exist:

- Username: `admin`
- Password: `admin123`

For production use, change this immediately and use secure environment-specific credentials.

---

## API Endpoints (Read-only)

Base prefix: `/api`

- `GET /api/students`
- `GET /api/students/<student_id>`
- `GET /api/companies`
- `GET /api/companies/<company_id>`
- `GET /api/drives`
- `GET /api/drives/<drive_id>`
- `GET /api/applications`
- `GET /api/applications/<app_id>`
- `GET /api/stats`

Access is role-aware and requires authentication.

---

## Testing

Run all tests:

```bash
pytest -q
```

Run by module examples:

```bash
pytest tests/test_auth.py -q
pytest tests/test_student.py -q
pytest tests/test_company.py -q
pytest tests/test_admin.py -q
pytest tests/test_api.py -q
pytest tests/test_models.py -q
```

Test setup uses in-memory SQLite and disables CSRF for fast isolated execution.

---

## Security and Validation Notes

- Password hashing via Werkzeug.
- Role-check decorators on protected routes.
- Input validation for email/phone/URL.
- Upload extension restrictions (`pdf`, `doc`, `docx`) and max file size guard.
- CSRF enabled globally, with API blueprint exempted for read-only JSON routes.
- Account flags: `is_active_account` and `is_blacklisted` enforced at login.

---

## Current Limitations

- Default DB is SQLite (not ideal for high concurrency production workloads).
- No migrations tool configured yet (e.g., Flask-Migrate/Alembic).
- No pinned dependency lockfile in this repository snapshot.
- SMTP/webhook integrations require real environment configuration for full functionality.

---

## Suggested Next Improvements

1. Add `requirements.txt` (or `pyproject.toml`) with pinned versions.
2. Add Flask-Migrate for schema evolution.
3. Add Docker + `docker-compose` for app + Redis + worker + beat.
4. Add CI pipeline for tests and lint checks.
5. Add role-specific API write endpoints with CSRF/JWT strategy.

---

## License

Add your preferred license here (MIT/Apache-2.0/etc.).
