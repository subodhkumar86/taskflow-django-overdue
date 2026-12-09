from django.urls import path

from .views import (
    CloseOverdueTaskView,
    HealthCheckView,
    OverdueSyncView,
    OverdueTaskListView,
    TaskStatusTransitionView,
)

urlpatterns = [
    path("health/", HealthCheckView.as_view(), name="health-check"),
    path("overdue/sync/", OverdueSyncView.as_view(), name="overdue-sync"),
    path("overdue/tasks/", OverdueTaskListView.as_view(), name="overdue-task-list"),
    path(
        "overdue/tasks/<int:task_id>/status/",
        TaskStatusTransitionView.as_view(),
        name="overdue-task-status",
    ),
    path(
        "overdue/tasks/<int:task_id>/close/",
        CloseOverdueTaskView.as_view(),
        name="overdue-task-close",
    ),
]
