# Overdue Task Service (Django)

Django + DRF service that handles overdue task rules on the shared MySQL database created by the Laravel backend.

## Overdue Rules
1. Past-due tasks not marked `DONE` or `CLOSED` are automatically updated to `OVERDUE`.
2. `OVERDUE` tasks cannot move back to `IN_PROGRESS` (returns `422`).
3. Only `admin` users can close an `OVERDUE` task (non-admins get `403`).

## Auth
Accepts either:
- `Authorization: Bearer <sanctum_token>` (verified against Laravel's `personal_access_tokens` table)
- `X-Service-Key` + `X-Actor-Id` for internal calls from the Laravel API

## Setup

```bash
pip install -r requirements.txt
cp .env.example .env
# Update MySQL credentials in .env to match Laravel
python manage.py runserver 0.0.0.0:8001
```

Run scheduled overdue check manually or as a loop:

```bash
python manage.py mark_overdue_tasks
python manage.py mark_overdue_tasks --loop --interval 60
```

## Tests

```bash
python manage.py test
```

## Endpoints

| Method | Route | Access | Description |
|---|---|---|---|
| GET | `/api/health/` | Public | Health check |
| POST | `/api/overdue/sync/` | Auth / Service | Mark past-due non-DONE tasks as `OVERDUE` |
| GET | `/api/overdue/tasks/` | Auth | List overdue tasks |
| PATCH | `/api/overdue/tasks/<id>/status/` | Assignee / Admin | Validate transition and update status |
| POST | `/api/overdue/tasks/<id>/close/` | Admin | Close an overdue task |
