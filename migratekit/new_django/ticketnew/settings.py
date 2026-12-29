"""新 Django 5.1 + DRF 3.15 + PostgreSQL 17 配置。"""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = "ticketkit-django-insecure-synthetic-20261227"
DEBUG = False
ALLOWED_HOSTS = ["*"]

INSTALLED_APPS = [
    "django.contrib.contenttypes",
    "django.contrib.auth",
    "rest_framework",
    "tickets",
]

MIDDLEWARE = [
    "django.middleware.common.CommonMiddleware",
]

ROOT_URLCONF = "ticketnew.urls"
WSGI_APPLICATION = "ticketnew.wsgi.application"
TEMPLATES = []
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.environ.get("MIGRATEKIT_DB_NAME", "migratekit"),
        "USER": os.environ.get("MIGRATEKIT_DB_USER", "postgres"),
        "PASSWORD": os.environ.get("MIGRATEKIT_DB_PASSWORD", "clawhunt123"),
        "HOST": os.environ.get("MIGRATEKIT_DB_HOST", "127.0.0.1"),
        "PORT": os.environ.get("MIGRATEKIT_DB_PORT", "5433"),
        "CONN_MAX_AGE": None,
        "CONN_HEALTH_CHECKS": False,
        "OPTIONS": {"connect_timeout": 10},
    }
}

LANGUAGE_CODE = "zh-hans"
TIME_ZONE = "UTC"
USE_I18N = False
USE_TZ = True

REST_FRAMEWORK = {
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PARSER_CLASSES": ["rest_framework.parsers.JSONParser"],
    "DEFAULT_AUTHENTICATION_CLASSES": [],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.AllowAny"],
    "UNAUTHENTICATED_USER": None,
    "UNICODE_JSON": True,
    "COMPACT_JSON": True,
    "COERCE_DECIMAL_TO_STRING": False,
}

handler404 = "tickets.exceptions.json_404"
handler500 = "tickets.exceptions.json_500"

APPEND_SLASH = False
DATA_UPLOAD_MAX_MEMORY_SIZE = 4 * 1024 * 1024
