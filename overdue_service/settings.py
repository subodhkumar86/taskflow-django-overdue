import os
import sys
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

SECRET_KEY = os.getenv("DJANGO_SECRET_KEY", "dev-insecure-taskflow-key-change-me")
DEBUG = os.getenv("DJANGO_DEBUG", "true").lower() in ("1", "true", "yes")

ALLOWED_HOSTS = [
    host.strip()
    for host in os.getenv("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")
    if host.strip()
]

RENDER_HOSTNAME = os.getenv("RENDER_EXTERNAL_HOSTNAME")
if RENDER_HOSTNAME and RENDER_HOSTNAME not in ALLOWED_HOSTS:
    ALLOWED_HOSTS.append(RENDER_HOSTNAME)

INSTALLED_APPS = [
    "django.contrib.contenttypes",
    "django.contrib.auth",
    "corsheaders",
    "rest_framework",
    "tasks_overdue",
]

MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.common.CommonMiddleware",
]

ROOT_URLCONF = "overdue_service.urls"

TEMPLATES = []

WSGI_APPLICATION = "overdue_service.wsgi.application"
ASGI_APPLICATION = "overdue_service.asgi.application"

TESTING = "test" in sys.argv
DB_ENGINE = os.getenv("DB_ENGINE", "mysql").lower()

if TESTING or DB_ENGINE == "sqlite":
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": ":memory:" if TESTING else os.getenv("SQLITE_DB_PATH", str(BASE_DIR / "db.sqlite3")),
        }
    }
    USE_MANAGED_TABLES = TESTING or (
        os.getenv("DJANGO_MANAGED_TABLES", "false").lower() in ("1", "true", "yes")
    )
else:
    mysql_options = {
        "charset": "utf8mb4",
    }
    if os.getenv("DB_SSL_REQUIRED", "false").lower() in ("1", "true", "yes"):
        verify_ssl = os.getenv("DB_SSL_VERIFY", "true").lower() in ("1", "true", "yes")
        if verify_ssl:
            mysql_options["ssl"] = {"ca": os.getenv("DB_SSL_CA", "/etc/ssl/certs/ca-certificates.crt")}
        else:
            mysql_options["ssl"] = {"check_hostname": False, "verify_mode": "none"}

    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.mysql",
            "NAME": os.getenv("DB_NAME", "task_management"),
            "USER": os.getenv("DB_USER", "root"),
            "PASSWORD": os.getenv("DB_PASSWORD", ""),
            "HOST": os.getenv("DB_HOST", "127.0.0.1"),
            "PORT": os.getenv("DB_PORT", "3306"),
            "CONN_MAX_AGE": 60,
            "CONN_HEALTH_CHECKS": True,
            "OPTIONS": mysql_options,
        }
    }
    USE_MANAGED_TABLES = os.getenv("DJANGO_MANAGED_TABLES", "false").lower() in ("1", "true", "yes")

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = False
USE_TZ = True

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

CORS_ALLOWED_ORIGINS = [
    origin.strip()
    for origin in os.getenv(
        "CORS_ALLOWED_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
    ).split(",")
    if origin.strip()
]

INTERNAL_SERVICE_KEY = os.getenv(
    "INTERNAL_SERVICE_KEY", "shared-internal-service-secret-change-me"
)

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "tasks_overdue.authentication.ServiceOrSanctumAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    "DEFAULT_RENDERER_CLASSES": [
        "rest_framework.renderers.JSONRenderer",
    ],
    "EXCEPTION_HANDLER": "tasks_overdue.exceptions.custom_exception_handler",
    "UNAUTHENTICATED_USER": None,
}
