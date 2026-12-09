from django.urls import include, path

urlpatterns = [
    path("api/", include("tasks_overdue.urls")),
]
