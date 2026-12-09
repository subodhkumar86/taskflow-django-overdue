# TaskFlow — Django Overdue Task Handling Service

Dedicated **Django 5 + Django REST Framework** microservice responsible for **Overdue Task Handling** in the Task & Project Management System, connected to the same MySQL database as the Laravel backend.

## Business Rules Implemented

1. **Automatic Overdue Marking**:
   - Any task with `due_date < now()` whose status is not `DONE` (or `CLOSED`) automatically transitions to `OVERDUE`.
   - Triggered automatically via:
     - `POST /api/overdue/sync/` (called by Laravel & React)
     - On-read / on-update automatic evaluation in `OverdueTaskService`
     - Scheduled Django management command: `python manage.py mark_overdue_tasks` (and `--loop --interval 60` daemon mode)
2. **Prevent Returning to WIP (`IN_PROGRESS`)**:
   - An `OVERDUE` task **cannot** transition back to `IN_PROGRESS`. Enforced in `OverdueTaskService`, DRF views (returns HTTP `422 Unprocessable Entity`), and Django model `clean()`.
3. **Admin-Only Overdue Closure**:
   - Only users with `role = 'admin'` can close an `OVERDUE` task (`POST /api/overdue/tasks/<id>/close/` or `PATCH` to `CLOSED`). Regular users receive HTTP `403 Forbidden`.

## Authentication

Supports two authentication methods seamlessly:
- **Laravel Sanctum Bearer Token**: `Authorization: Bearer <token_id>|<plain_token>` — verified directly against Laravel's `personal_access_tokens` MySQL table (SHA-256 hash lookup).
- **Internal Service Key**: `X-Service-Key` + `X-Actor-Id` — used when Laravel delegates overdue operations server-to-server.

## API Endpoints

| Method | Endpoint | Access | Description |
|--------|----------|--------|-------------|
| `GET` | `/api/health/` | Public | Service health check |
| `POST` | `/api/overdue/sync/` | Auth / Service | Scan MySQL and mark past-due non-DONE tasks as `OVERDUE` |
| `GET` | `/api/overdue/tasks/` | Auth | Auto-sync and list overdue tasks (Admins see all; Users see assigned) |
| `PATCH` | `/api/overdue/tasks/<id>/status/` | Assignee / Admin | Validate & update task status (blocks `OVERDUE -> IN_PROGRESS`) |
| `POST` | `/api/overdue/tasks/<id>/close/` | Admin Only | Close an `OVERDUE` task (`status = CLOSED`, records `closed_by` & `closed_at`) |

## Local Setup

### Prerequisites
- Python 3.11+
- Shared MySQL database migrated by the Laravel backend

### Steps
```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate

pip install -r requirements.txt
cp .env.example .env
# Edit .env with your MySQL credentials matching Laravel's DB

python manage.py runserver 0.0.0.0:8001
```

### Run Scheduled Overdue Check Manually
```bash
python manage.py mark_overdue_tasks
# Or run continuously every 60 seconds:
python manage.py mark_overdue_tasks --loop --interval 60
```

### Run Automated Tests (Uses In-Memory SQLite)
```bash
python manage.py test
```

## Docker Deployment
```bash
docker build -t taskflow-django .
docker run -p 8001:8001 --env-file .env taskflow-django
```
