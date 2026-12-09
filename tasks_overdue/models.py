from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone


MANAGED_TABLES = getattr(settings, "USE_MANAGED_TABLES", False)


class AppUser(models.Model):
    ROLE_ADMIN = "admin"
    ROLE_USER = "user"

    id = models.BigAutoField(primary_key=True)
    name = models.CharField(max_length=255)
    email = models.EmailField(unique=True)
    password = models.CharField(max_length=255)
    role = models.CharField(max_length=20, default=ROLE_USER)
    created_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "users"
        managed = MANAGED_TABLES

    @property
    def is_authenticated(self) -> bool:
        return True

    @property
    def is_admin(self) -> bool:
        return self.role == self.ROLE_ADMIN

    def __str__(self) -> str:
        return f"{self.name} ({self.role})"


class PersonalAccessToken(models.Model):
    id = models.BigAutoField(primary_key=True)
    tokenable_type = models.CharField(max_length=255)
    tokenable_id = models.BigIntegerField()
    name = models.CharField(max_length=255)
    token = models.CharField(max_length=64, unique=True)
    abilities = models.TextField(null=True, blank=True)
    last_used_at = models.DateTimeField(null=True, blank=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "personal_access_tokens"
        managed = MANAGED_TABLES


class Project(models.Model):
    id = models.BigAutoField(primary_key=True)
    name = models.CharField(max_length=255)
    description = models.TextField(null=True, blank=True)
    created_by = models.ForeignKey(
        AppUser,
        on_delete=models.CASCADE,
        db_column="created_by",
        related_name="created_projects",
    )
    created_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "projects"
        managed = MANAGED_TABLES

    def __str__(self) -> str:
        return self.name


class Task(models.Model):
    STATUS_TODO = "TODO"
    STATUS_IN_PROGRESS = "IN_PROGRESS"
    STATUS_DONE = "DONE"
    STATUS_OVERDUE = "OVERDUE"
    STATUS_CLOSED = "CLOSED"

    STATUS_CHOICES = [
        (STATUS_TODO, "To Do"),
        (STATUS_IN_PROGRESS, "In Progress"),
        (STATUS_DONE, "Done"),
        (STATUS_OVERDUE, "Overdue"),
        (STATUS_CLOSED, "Closed"),
    ]

    PRIORITY_LOW = "LOW"
    PRIORITY_MEDIUM = "MEDIUM"
    PRIORITY_HIGH = "HIGH"

    PRIORITY_CHOICES = [
        (PRIORITY_LOW, "Low"),
        (PRIORITY_MEDIUM, "Medium"),
        (PRIORITY_HIGH, "High"),
    ]

    id = models.BigAutoField(primary_key=True)
    project = models.ForeignKey(
        Project,
        on_delete=models.CASCADE,
        db_column="project_id",
        related_name="tasks",
    )
    assigned_to = models.ForeignKey(
        AppUser,
        on_delete=models.CASCADE,
        db_column="assigned_to",
        related_name="assigned_tasks",
    )
    created_by = models.ForeignKey(
        AppUser,
        on_delete=models.CASCADE,
        db_column="created_by",
        related_name="created_tasks",
    )
    title = models.CharField(max_length=255)
    description = models.TextField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_TODO)
    priority = models.CharField(max_length=20, choices=PRIORITY_CHOICES, default=PRIORITY_MEDIUM)
    due_date = models.DateTimeField()
    closed_at = models.DateTimeField(null=True, blank=True)
    closed_by = models.ForeignKey(
        AppUser,
        on_delete=models.SET_NULL,
        db_column="closed_by",
        null=True,
        blank=True,
        related_name="closed_tasks",
    )
    created_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "tasks"
        managed = MANAGED_TABLES

    def is_past_due(self) -> bool:
        return (
            self.due_date is not None
            and self.due_date < timezone.now()
            and self.status not in (self.STATUS_DONE, self.STATUS_CLOSED)
        )

    def clean(self) -> None:
        super().clean()
        if self.pk:
            previous = Task.objects.filter(pk=self.pk).values_list("status", flat=True).first()
            if previous == self.STATUS_OVERDUE and self.status == self.STATUS_IN_PROGRESS:
                raise ValidationError("Overdue tasks cannot return to IN_PROGRESS (WIP).")

    def __str__(self) -> str:
        return f"[{self.status}] {self.title}"
