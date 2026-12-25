"""
Django settings for learning_platform project.

All secrets and deployment options are read from environment
variables (loaded from BASE_DIR/.env). Never hard-code secrets here.
"""

import os
from pathlib import Path
from urllib.parse import unquote, urlparse

from .env import load_env


# ==========================================================
# BASE DIRECTORY
# ==========================================================

BASE_DIR = Path(__file__).resolve().parent.parent

load_env(BASE_DIR / ".env")


def env_bool(name, default=False):

    return os.environ.get(name, str(default)).strip().lower() in (
        "1", "true", "yes", "on",
    )


def env_list(name, default=""):
    """Comma separated string -> list of strings."""

    raw = os.environ.get(name, default)

    return [item.strip() for item in raw.split(",") if item.strip()]


# ==========================================================
# SECURITY
# ==========================================================

# Default DEBUG to False so an accidental deploy is safe.
DEBUG = env_bool("DJANGO_DEBUG", False)

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY")

if not SECRET_KEY:

    if DEBUG:

        # Development convenience only.
        SECRET_KEY = "dev-insecure-local-only-key-change-me"

    else:

        raise RuntimeError(
            "DJANGO_SECRET_KEY is not set. Define it in the .env file."
        )

ALLOWED_HOSTS = env_list(
    "DJANGO_ALLOWED_HOSTS",
    "localhost,127.0.0.1",
)

# Auto-support Render.com / Railway / Cloud external hostnames
RENDER_EXTERNAL_HOSTNAME = os.environ.get("RENDER_EXTERNAL_HOSTNAME", "").strip()
if RENDER_EXTERNAL_HOSTNAME and RENDER_EXTERNAL_HOSTNAME not in ALLOWED_HOSTS:
    ALLOWED_HOSTS.append(RENDER_EXTERNAL_HOSTNAME)

# Required for cross-host form POSTs when serving over LAN or HTTPS cloud
CSRF_TRUSTED_ORIGINS = env_list(
    "DJANGO_CSRF_TRUSTED_ORIGINS",
    "http://localhost:8000,http://127.0.0.1:8000",
)
if RENDER_EXTERNAL_HOSTNAME:
    render_origin = f"https://{RENDER_EXTERNAL_HOSTNAME}"
    if render_origin not in CSRF_TRUSTED_ORIGINS:
        CSRF_TRUSTED_ORIGINS.append(render_origin)

# Trust X-Forwarded-Proto header from cloud reverse proxies (Render/Cloudflare/Railway)
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")


# ==========================================================
# APPLICATIONS
# ==========================================================

INSTALLED_APPS = [
    # Django Apps
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",

    # Third Party Apps
    "whitenoise.runserver_nostatic",

    # Local Apps
    "accounts",
    "courses",
]


# ==========================================================
# MIDDLEWARE
# ==========================================================

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",

    # Serves STATICFILES_DIR/collected static files in production.
    "whitenoise.middleware.WhiteNoiseMiddleware",

    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]


# ==========================================================
# URL
# ==========================================================

ROOT_URLCONF = "learning_platform.urls"


# ==========================================================
# TEMPLATE
# ==========================================================

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [
            BASE_DIR / "templates",
        ],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "learning_platform.context_processors.site_language",
            ],
        },
    },
]


# ==========================================================
# WSGI
# ==========================================================

WSGI_APPLICATION = "learning_platform.wsgi.application"


# ==========================================================
# DATABASE
# ==========================================================

DATABASE_URL = os.environ.get("DATABASE_URL", "").strip()

if DATABASE_URL:
    _parsed_db = urlparse(DATABASE_URL)
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": _parsed_db.path.lstrip("/"),
            "USER": unquote(_parsed_db.username or ""),
            "PASSWORD": unquote(_parsed_db.password or ""),
            "HOST": _parsed_db.hostname or "localhost",
            "PORT": str(_parsed_db.port or 5432),
            "CONN_MAX_AGE": 600,
        }
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": os.environ.get("DB_NAME", "learning_platform_db"),
            "USER": os.environ.get("DB_USER", "postgres"),
            "PASSWORD": os.environ.get("DB_PASSWORD", ""),
            "HOST": os.environ.get("DB_HOST", "localhost"),
            "PORT": os.environ.get("DB_PORT", "5432"),
        }
    }


# ==========================================================
# CUSTOM USER MODEL
# ==========================================================

AUTH_USER_MODEL = "accounts.CustomUser"


# ==========================================================
# PAYMENT (mobile wallet numbers shown at checkout)
# ==========================================================

PAYMENT_NUMBERS = {
    "BKASH": os.environ.get("PAYMENT_BKASH_NUMBER", "01746-974946"),
    "NAGAD": os.environ.get("PAYMENT_NAGAD_NUMBER", "01939-931139"),
    "ROCKET": os.environ.get("PAYMENT_ROCKET_NUMBER", "01746-974946"),
}

# Secret token used by Android SMS Forwarder / MacroDroid to authenticate
# incoming bKash/Nagad SMS webhooks (set in .env, never hard-code in git).
SMS_WEBHOOK_SECRET = os.environ.get("SMS_WEBHOOK_SECRET", "").strip()


# ==========================================================
# LOGIN SETTINGS
# ==========================================================

LOGIN_URL = "accounts:login"

LOGIN_REDIRECT_URL = "accounts:dashboard"

LOGOUT_REDIRECT_URL = "home"

# ==========================================================
# GOOGLE OAUTH 2.0 SIGN-IN (configure in .env)
# ==========================================================

GOOGLE_OAUTH_CLIENT_ID = os.environ.get("GOOGLE_OAUTH_CLIENT_ID", "").strip()

GOOGLE_OAUTH_CLIENT_SECRET = os.environ.get("GOOGLE_OAUTH_CLIENT_SECRET", "").strip()

GOOGLE_OAUTH_REDIRECT_URI = os.environ.get("GOOGLE_OAUTH_REDIRECT_URI", "").strip()


# ==========================================================
# PASSWORD VALIDATION
# ==========================================================

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "accounts.validators.EnhancedUserAttributeSimilarityValidator",
        "OPTIONS": {
            "user_attributes": (
                "username",
                "first_name",
                "last_name",
                "email",
                "phone_number",
            ),
            "max_similarity": 0.6,
        },
    },
    {
        "NAME": "accounts.validators.StrictMinimumLengthValidator",
        "OPTIONS": {
            "min_length": 8,
        },
    },
    {
        "NAME": "django.contrib.auth.password_validation.CommonPasswordValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.NumericPasswordValidator",
    },
]


# ==========================================================
# INTERNATIONALIZATION
# ==========================================================

LANGUAGE_CODE = "en-us"

TIME_ZONE = "Asia/Dhaka"

USE_I18N = True

USE_TZ = True


# ==========================================================
# STATIC FILES
# ==========================================================

STATIC_URL = "/static/"

STATICFILES_DIRS = [
    BASE_DIR / "static",
]

# Whitenoise serves everything below this directory.
STATIC_ROOT = BASE_DIR / "staticfiles"

STORAGES = {
    "default": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
    },
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedStaticFilesStorage",
    },
}


# ==========================================================
# MEDIA FILES
# ==========================================================

MEDIA_URL = "/media/"

MEDIA_ROOT = BASE_DIR / "media"


# ==========================================================
# SECURITY HARDENING (HTTP LAN deployment)
# ==========================================================

SECURE_CONTENT_TYPE_NOSNIFF = True

X_FRAME_OPTIONS = "SAMEORIGIN"

SESSION_COOKIE_HTTPONLY = True

CSRF_COOKIE_HTTPONLY = False

DATA_UPLOAD_MAX_MEMORY_SIZE = 250 * 1024 * 1024  # 250 MB (for full textbook PDF uploads)

FILE_UPLOAD_MAX_MEMORY_SIZE = 250 * 1024 * 1024  # 250 MB

# NOTE: no HSTS / SSL_REDIRECT while the LAN serves plain HTTP.
# Enable these when HTTPS (with a certificate) is introduced:
#   SECURE_SSL_REDIRECT = True
#   SESSION_COOKIE_SECURE = True
#   CSRF_COOKIE_SECURE = True
#   SECURE_HSTS_SECONDS = 31536000
#   SECURE_HSTS_INCLUDE_SUBDOMAINS = True
#   SECURE_HSTS_PRELOAD = True


# ==========================================================
# DEFAULT PRIMARY KEY
# ==========================================================

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"


# ==========================================================
# CUSTOM ERROR PAGES
# ==========================================================

handler400 = "accounts.views.custom_400"

handler403 = "accounts.views.custom_403"

handler404 = "accounts.views.custom_404"

handler500 = "accounts.views.custom_500"
