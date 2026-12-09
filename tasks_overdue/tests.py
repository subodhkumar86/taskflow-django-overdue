import hashlib
from datetime import timedelta

from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from tasks_overdue.models import AppUser, PersonalAccessToken, Project, Task


class OverdueTaskHandlingTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        now = timezone.now()

        self.admin = AppUser.objects.create(
            name="Admin User",
            email="admin@example.com",
            password="hashed-password",
            role=AppUser.ROLE_ADMIN,
            created_at=now,
            updated_at=now,
        )
        self.member = AppUser.objects.create(
            name="Regular User",
            email="user@example.com",
            password="hashed-password",
            role=AppUser.ROLE_USER,
            created_at=now,
            updated_at=now,
        )
        self.project = Project.objects.create(
            name="Core Platform",
            description="Platform engineering tasks",
            created_by=self.admin,
            created_at=now,
            updated_at=now,
        )

        self.admin_token = self._create_sanctum_token(self.admin, "admin-secret-token")
        self.user_token = self._create_sanctum_token(self.member, "user-secret-token")

    def _create_sanctum_token(self, user: AppUser, plain_secret: str) -> str:
        hashed = hashlib.sha256(plain_secret.encode("utf-8")).hexdigest()
        record = PersonalAccessToken.objects.create(
            tokenable_type="App\\Models\\User",
            tokenable_id=user.id,
            name="api-token",
            token=hashed,
        )
        return f"{record.id}|{plain_secret}"

    def _create_task(self, status: str, days_offset: int, title: str = "Sample Task") -> Task:
        now = timezone.now()
        return Task.objects.create(
            project=self.project,
            assigned_to=self.member,
            created_by=self.admin,
            title=title,
            description="Task description",
            status=status,
            priority=Task.PRIORITY_HIGH,
            due_date=now + timedelta(days=days_offset),
            created_at=now,
            updated_at=now,
        )

    def test_past_due_non_done_tasks_automatically_become_overdue(self):
        past_todo = self._create_task(Task.STATUS_TODO, -2, "Past TODO")
        past_wip = self._create_task(Task.STATUS_IN_PROGRESS, -1, "Past WIP")
        past_done = self._create_task(Task.STATUS_DONE, -3, "Past DONE")
        future_todo = self._create_task(Task.STATUS_TODO, 3, "Future TODO")

        call_command("mark_overdue_tasks")

        past_todo.refresh_from_db()
        past_wip.refresh_from_db()
        past_done.refresh_from_db()
        future_todo.refresh_from_db()

        self.assertEqual(past_todo.status, Task.STATUS_OVERDUE)
        self.assertEqual(past_wip.status, Task.STATUS_OVERDUE)
        self.assertEqual(past_done.status, Task.STATUS_DONE)
        self.assertEqual(future_todo.status, Task.STATUS_TODO)

    def test_overdue_task_cannot_return_to_in_progress(self):
        task = self._create_task(Task.STATUS_OVERDUE, -2, "Overdue Task")

        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {self.user_token}")
        response = self.client.patch(
            f"/api/overdue/tasks/{task.id}/status/",
            {"status": Task.STATUS_IN_PROGRESS},
            format="json",
        )

        self.assertEqual(response.status_code, 422)
        self.assertFalse(response.json()["success"])
        self.assertIn("IN_PROGRESS", response.json()["message"])

        task.refresh_from_db()
        self.assertEqual(task.status, Task.STATUS_OVERDUE)

    def test_only_admins_can_close_overdue_tasks(self):
        task = self._create_task(Task.STATUS_OVERDUE, -2, "Needs Admin Closure")

        # Regular user must be forbidden
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {self.user_token}")
        user_response = self.client.post(f"/api/overdue/tasks/{task.id}/close/")
        self.assertEqual(user_response.status_code, 403)

        # Admin can close overdue task
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {self.admin_token}")
        admin_response = self.client.post(f"/api/overdue/tasks/{task.id}/close/")
        self.assertEqual(admin_response.status_code, 200)
        self.assertTrue(admin_response.json()["success"])
        self.assertEqual(admin_response.json()["data"]["status"], Task.STATUS_CLOSED)

        task.refresh_from_db()
        self.assertEqual(task.status, Task.STATUS_CLOSED)
        self.assertEqual(task.closed_by_id, self.admin.id)
        self.assertIsNotNone(task.closed_at)

    def test_overdue_list_auto_syncs_and_filters_by_role(self):
        past_task = self._create_task(Task.STATUS_IN_PROGRESS, -1, "Auto Overdue")

        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {self.admin_token}")
        response = self.client.get("/api/overdue/tasks/")
        self.assertEqual(response.status_code, 200)
        ids = [item["id"] for item in response.json()["data"]]
        self.assertIn(past_task.id, ids)

    def test_unauthenticated_returns_401_and_404_uses_standard_json(self):
        unauth = self.client.get("/api/overdue/tasks/")
        self.assertEqual(unauth.status_code, 401)
        self.assertFalse(unauth.json()["success"])

        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {self.admin_token}")
        missing = self.client.post("/api/overdue/tasks/999999/close/")
        self.assertEqual(missing.status_code, 404)
        self.assertFalse(missing.json()["success"])
