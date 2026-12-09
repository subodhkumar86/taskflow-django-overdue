from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Task
from .serializers import TaskSerializer, TaskStatusUpdateSerializer
from .services import DomainRuleError, OverdueTaskService


def api_response(success: bool, message: str, data=None, status_code: int = 200, errors=None):
    payload = {
        "success": success,
        "message": message,
        "data": data,
    }
    if errors is not None:
        payload["errors"] = errors
    return Response(payload, status=status_code)


class HealthCheckView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        return api_response(
            True,
            "TaskFlow Django Overdue Service is running.",
            data={
                "service": "django-overdue-service",
                "timestamp": timezone.now().isoformat(),
            },
        )


class OverdueSyncView(APIView):
    def post(self, request):
        result = OverdueTaskService.sync_overdue_tasks()
        return api_response(
            True,
            f"Overdue sync complete. {result.updated_count} task(s) marked as OVERDUE.",
            data={
                "updated_count": result.updated_count,
                "task_ids": result.task_ids,
                "checked_at": result.checked_at,
                "source": "django",
            },
        )


class OverdueTaskListView(APIView):
    def get(self, request):
        # Always evaluate past-due tasks automatically before returning results
        OverdueTaskService.sync_overdue_tasks()

        queryset = (
            Task.objects.select_related("project", "assigned_to", "closed_by")
            .filter(status=Task.STATUS_OVERDUE)
            .order_by("due_date")
        )

        if not request.user.is_admin:
            queryset = queryset.filter(assigned_to_id=request.user.id)

        serializer = TaskSerializer(queryset, many=True)
        return api_response(
            True,
            "Overdue tasks retrieved successfully.",
            data=serializer.data,
        )


class TaskStatusTransitionView(APIView):
    def patch(self, request, task_id: int):
        task = get_object_or_404(
            Task.objects.select_related("project", "assigned_to", "closed_by"),
            pk=task_id,
        )

        serializer = TaskStatusUpdateSerializer(data=request.data)
        if not serializer.is_valid():
            return api_response(
                False,
                "Validation failed.",
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                errors=serializer.errors,
            )

        try:
            updated_task = OverdueTaskService.update_task_status(
                task=task,
                new_status=serializer.validated_data["status"],
                actor=request.user,
            )
        except DomainRuleError as exc:
            return api_response(False, exc.message, status_code=exc.status_code)

        return api_response(
            True,
            "Task status updated successfully.",
            data=TaskSerializer(updated_task).data,
        )


class CloseOverdueTaskView(APIView):
    def post(self, request, task_id: int):
        task = get_object_or_404(
            Task.objects.select_related("project", "assigned_to", "closed_by"),
            pk=task_id,
        )

        try:
            closed_task = OverdueTaskService.close_overdue_task(
                task=task,
                actor=request.user,
            )
        except DomainRuleError as exc:
            return api_response(False, exc.message, status_code=exc.status_code)

        return api_response(
            True,
            "Overdue task closed successfully.",
            data=TaskSerializer(closed_task).data,
        )
