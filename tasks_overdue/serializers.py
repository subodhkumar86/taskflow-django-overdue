from rest_framework import serializers

from .models import AppUser, Project, Task


class UserSummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = AppUser
        fields = ["id", "name", "email", "role"]


class ProjectSummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = Project
        fields = ["id", "name"]


class TaskSerializer(serializers.ModelSerializer):
    project = ProjectSummarySerializer(read_only=True)
    assignee = UserSummarySerializer(source="assigned_to", read_only=True)
    closer = UserSummarySerializer(source="closed_by", read_only=True)
    is_overdue = serializers.SerializerMethodField()

    class Meta:
        model = Task
        fields = [
            "id",
            "project_id",
            "title",
            "description",
            "status",
            "priority",
            "due_date",
            "is_overdue",
            "assigned_to",
            "created_by",
            "closed_by",
            "closed_at",
            "project",
            "assignee",
            "closer",
            "created_at",
            "updated_at",
        ]

    def get_is_overdue(self, obj: Task) -> bool:
        return obj.status == Task.STATUS_OVERDUE or obj.is_past_due()


class TaskStatusUpdateSerializer(serializers.Serializer):
    status = serializers.ChoiceField(
        choices=[
            Task.STATUS_TODO,
            Task.STATUS_IN_PROGRESS,
            Task.STATUS_DONE,
            Task.STATUS_CLOSED,
        ]
    )
