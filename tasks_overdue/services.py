from dataclasses import dataclass
from typing import List

from django.db import transaction
from django.utils import timezone

from .models import AppUser, Task


class DomainRuleError(Exception):
    def __init__(self, message: str, status_code: int = 422):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


@dataclass
class OverdueSyncResult:
    updated_count: int
    task_ids: List[int]
    checked_at: str


class OverdueTaskService:
    """
    Core business logic for overdue task detection, status transition enforcement,
    and Admin-only overdue task closure.
    """

    @staticmethod
    @transaction.atomic
    def sync_overdue_tasks() -> OverdueSyncResult:
        """
        Rule 1: Tasks past their due date and NOT marked as DONE (or CLOSED)
        must automatically become OVERDUE.
        """
        now = timezone.now()
        queryset = Task.objects.filter(
            due_date__lt=now,
            status__in=[Task.STATUS_TODO, Task.STATUS_IN_PROGRESS],
        )

        task_ids = list(queryset.values_list("id", flat=True))
        updated_count = 0
        if task_ids:
            updated_count = Task.objects.filter(id__in=task_ids).update(
                status=Task.STATUS_OVERDUE,
                updated_at=now,
            )

        return OverdueSyncResult(
            updated_count=updated_count,
            task_ids=task_ids,
            checked_at=now.isoformat(),
        )

    @staticmethod
    def ensure_task_overdue_state(task: Task) -> Task:
        """
        Evaluates a single task immediately against the current timestamp.
        """
        if task.is_past_due() and task.status != Task.STATUS_OVERDUE:
            task.status = Task.STATUS_OVERDUE
            task.updated_at = timezone.now()
            task.save(update_fields=["status", "updated_at"])
        return task

    @classmethod
    @transaction.atomic
    def update_task_status(cls, task: Task, new_status: str, actor: AppUser) -> Task:
        """
        Enforces all overdue business rules on status transitions:
        - Automatically marks task OVERDUE if past due date and not DONE.
        - Users can only update tasks assigned to them.
        - Rule 2: OVERDUE tasks cannot return to IN_PROGRESS (WIP).
        - Rule 3: Only Admins can close (CLOSED) overdue tasks.
        """
        if not actor.is_admin and task.assigned_to_id != actor.id:
            raise DomainRuleError(
                "You can only update the status of tasks assigned to you.",
                status_code=403,
            )

        cls.ensure_task_overdue_state(task)

        valid_targets = {
            Task.STATUS_TODO,
            Task.STATUS_IN_PROGRESS,
            Task.STATUS_DONE,
            Task.STATUS_CLOSED,
        }
        if new_status not in valid_targets:
            raise DomainRuleError(
                f"Invalid target status '{new_status}'. Allowed: {', '.join(sorted(valid_targets))}.",
                status_code=422,
            )

        if task.status == Task.STATUS_CLOSED:
            raise DomainRuleError("Closed tasks cannot be modified.", status_code=422)

        # Rule 2: Overdue tasks cannot return to IN_PROGRESS (WIP)
        if task.status == Task.STATUS_OVERDUE and new_status == Task.STATUS_IN_PROGRESS:
            raise DomainRuleError(
                "Overdue tasks cannot return to IN_PROGRESS (WIP).",
                status_code=422,
            )

        # Rule 3: Only Admins can close overdue tasks
        if new_status == Task.STATUS_CLOSED and not actor.is_admin:
            raise DomainRuleError(
                "Only Admins can close overdue tasks.",
                status_code=403,
            )

        now = timezone.now()
        task.status = new_status
        task.updated_at = now
        update_fields = ["status", "updated_at"]

        if new_status == Task.STATUS_CLOSED:
            task.closed_at = now
            if isinstance(actor, AppUser):
                task.closed_by = actor
                update_fields.append("closed_by")
            update_fields.append("closed_at")

        task.full_clean(exclude=["project", "assigned_to", "created_by", "closed_by"])
        task.save(update_fields=update_fields)
        return task

    @classmethod
    @transaction.atomic
    def close_overdue_task(cls, task: Task, actor: AppUser) -> Task:
        """
        Rule 3: Only Admins can close overdue tasks.
        """
        if not actor.is_admin:
            raise DomainRuleError(
                "Only Admins can close overdue tasks.",
                status_code=403,
            )

        cls.ensure_task_overdue_state(task)

        if task.status != Task.STATUS_OVERDUE:
            raise DomainRuleError(
                f"Only OVERDUE tasks can be closed via this action. Current status: {task.status}.",
                status_code=422,
            )

        now = timezone.now()
        task.status = Task.STATUS_CLOSED
        task.closed_at = now
        task.updated_at = now
        update_fields = ["status", "closed_at", "updated_at"]

        if isinstance(actor, AppUser):
            task.closed_by = actor
            update_fields.append("closed_by")

        task.save(update_fields=update_fields)
        return task
