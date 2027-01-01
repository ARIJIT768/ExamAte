import os
import ssl
import sys
from datetime import timedelta
from pathlib import Path

import dj_database_url
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BASE_DIR.parent

load_dotenv(PROJECT_ROOT / ".env")
load_dotenv(BASE_DIR / ".env")


def env_bool(name: str, default: bool = False) -> bool:
    return os.getenv(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


def env_list(name: str, default: str = "") -> list[str]:
    raw = os.getenv(name, default)
    return [item.strip() for item in raw.split(",") if item.strip()]


SECRET_KEY = os.getenv(
    "DJANGO_SECRET_KEY",
    "django-insecure-local-dev-only-change-before-production",
)
DEBUG = env_bool("DJANGO_DEBUG", True)
ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1,backend")
RENDER_EXTERNAL_HOSTNAME = os.getenv("RENDER_EXTERNAL_HOSTNAME", "").strip()
if RENDER_EXTERNAL_HOSTNAME and RENDER_EXTERNAL_HOSTNAME not in ALLOWED_HOSTS:
    ALLOWED_HOSTS.append(RENDER_EXTERNAL_HOSTNAME)

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # Third-party apps
    "rest_framework",
    "rest_framework_simplejwt",
    "rest_framework_simplejwt.token_blacklist",
    "corsheaders",
    "drf_spectacular",
    # ExamMate domain apps
    "accounts",
    "academics",
    "documents",
    "ai_gateway",
    "ai_engine",
    "chat",
    "generators",
    "exports",
    "billing",
]

MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

# Database configuration: SQLite locally/in unit tests, Neon PostgreSQL + pgvector via DATABASE_URL
default_sqlite_url = f"sqlite:///{(BASE_DIR / 'db.sqlite3').as_posix()}"
_is_test_run = "pytest" in sys.modules or bool(os.getenv("PYTEST_CURRENT_TEST")) or sys.argv[1:2] == ["test"]
if _is_test_run:
    database_url = os.getenv("TEST_DATABASE_URL", "").strip() or default_sqlite_url
else:
    _is_schema_cmd = sys.argv[1:2] in (["migrate"], ["makemigrations"], ["dbshell"], ["showmigrations"])
    unpooled_url = os.getenv("DATABASE_URL_UNPOOLED", "").strip()
    pooled_url = os.getenv("DATABASE_URL", "").strip()
    database_url = (unpooled_url if (_is_schema_cmd and unpooled_url) else pooled_url) or default_sqlite_url

db_ssl_require = env_bool("DB_SSL_REQUIRE", "sslmode=require" in database_url)
if not db_ssl_require and database_url.startswith("postgres"):
    if not any(host in database_url for host in ("@localhost", "@127.0.0.1", "@postgres:")):
        db_ssl_require = True
DATABASES = {
    "default": dj_database_url.parse(
        database_url,
        conn_max_age=int(os.getenv("DB_CONN_MAX_AGE", "600")),
        conn_health_checks=True,
        ssl_require=db_ssl_require,
    )
}
# PgBouncer transaction pooler (Neon -pooler): disable psycopg3 prepared statements & server cursors
if database_url.startswith("postgres") and "-pooler" in database_url:
    DATABASES["default"].setdefault("OPTIONS", {})["prepare_threshold"] = None
    DATABASES["default"]["DISABLE_SERVER_SIDE_CURSORS"] = True

AUTH_USER_MODEL = "accounts.User"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 8}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = "Asia/Kolkata"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

STORAGE_BACKEND = "local" if _is_test_run else os.getenv("STORAGE_BACKEND", "local").strip().lower()
raw_media_root = os.getenv("MEDIA_ROOT", "media")
MEDIA_ROOT = Path(raw_media_root) if Path(raw_media_root).is_absolute() else BASE_DIR / raw_media_root
MEDIA_URL = "/private-media/"

if STORAGE_BACKEND == "s3":
    AWS_ACCESS_KEY_ID = os.getenv("AWS_ACCESS_KEY_ID", "")
    AWS_SECRET_ACCESS_KEY = os.getenv("AWS_SECRET_ACCESS_KEY", "")
    AWS_STORAGE_BUCKET_NAME = os.getenv("AWS_STORAGE_BUCKET_NAME", "")
    AWS_S3_ENDPOINT_URL = (
        os.getenv("AWS_S3_ENDPOINT_URL", "").strip()
        or os.getenv("AWS_ENDPOINT_URL_S3", "").strip()
        or None
    )
    AWS_S3_REGION_NAME = (
        os.getenv("AWS_S3_REGION_NAME", "").strip()
        or os.getenv("AWS_REGION", "").strip()
        or "auto"
    )
    AWS_S3_SIGNATURE_VERSION = os.getenv("AWS_S3_SIGNATURE_VERSION", "s3v4")
    AWS_S3_ADDRESSING_STYLE = os.getenv("AWS_S3_ADDRESSING_STYLE", "path")
    AWS_DEFAULT_ACL = os.getenv("AWS_DEFAULT_ACL", "").strip() or None
    AWS_QUERYSTRING_AUTH = True
    PRESIGNED_URL_EXPIRY_SECONDS = int(os.getenv("PRESIGNED_URL_EXPIRY_SECONDS", "300"))
    STORAGES = {
        "default": {
            "BACKEND": "storages.backends.s3.S3Storage",
        },
        "staticfiles": {
            "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage",
        },
    }
else:
    PRESIGNED_URL_EXPIRY_SECONDS = int(os.getenv("PRESIGNED_URL_EXPIRY_SECONDS", "300"))
    STORAGES = {
        "default": {
            "BACKEND": "django.core.files.storage.FileSystemStorage",
        },
        "staticfiles": {
            "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage",
        },
    }

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

from corsheaders.defaults import default_headers

# CORS & CSRF
CORS_ALLOWED_ORIGINS = env_list(
    "CORS_ALLOWED_ORIGINS",
    "http://localhost:5173,http://127.0.0.1:5173,http://localhost:8081,http://127.0.0.1:8081,http://localhost:3000",
)
if DEBUG:
    CORS_ALLOWED_ORIGIN_REGEXES = [
        r"^http://(localhost|127\.0\.0\.1)(:\d+)?$",
    ]
CORS_ALLOW_CREDENTIALS = True
CORS_ALLOW_HEADERS = [
    *default_headers,
    "x-device-fingerprint",
]
CSRF_TRUSTED_ORIGINS = env_list(
    "CSRF_TRUSTED_ORIGINS",
    "http://localhost:5173,http://127.0.0.1:5173,http://localhost:8081,http://127.0.0.1:8081,http://localhost:3000",
)
if RENDER_EXTERNAL_HOSTNAME:
    render_origin = f"https://{RENDER_EXTERNAL_HOSTNAME}"
    if render_origin not in CSRF_TRUSTED_ORIGINS:
        CSRF_TRUSTED_ORIGINS.append(render_origin)
    if render_origin not in CORS_ALLOWED_ORIGINS:
        CORS_ALLOWED_ORIGINS.append(render_origin)

# Production security settings
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
USE_X_FORWARDED_HOST = env_bool("DJANGO_USE_X_FORWARDED_HOST", not DEBUG)
SECURE_SSL_REDIRECT = env_bool("DJANGO_SECURE_SSL_REDIRECT", False)
SESSION_COOKIE_SECURE = env_bool("DJANGO_SESSION_COOKIE_SECURE", not DEBUG)
CSRF_COOKIE_SECURE = env_bool("DJANGO_CSRF_COOKIE_SECURE", not DEBUG)
SECURE_BROWSER_XSS_FILTER = True
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"
if not DEBUG:
    SECURE_HSTS_SECONDS = int(os.getenv("DJANGO_SECURE_HSTS_SECONDS", "31536000"))
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True

# Auth, DPDP & Abuse Guardrails
REQUIRE_EMAIL_VERIFICATION_FOR_AI = env_bool("REQUIRE_EMAIL_VERIFICATION_FOR_AI", False)
DPDP_PRIVACY_NOTICE_VERSION = os.getenv("DPDP_PRIVACY_NOTICE_VERSION", "2026-12-v2")

# Django REST Framework
AI_RATE_LIMIT_PER_MINUTE = int(os.getenv("AI_RATE_LIMIT_PER_MINUTE", "30"))

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": (
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ),
    "DEFAULT_PERMISSION_CLASSES": (
        "rest_framework.permissions.IsAuthenticated",
    ),
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 20,
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_THROTTLE_CLASSES": (
        "rest_framework.throttling.AnonRateThrottle",
        "rest_framework.throttling.UserRateThrottle",
    ),
    "DEFAULT_THROTTLE_RATES": {
        "anon": os.getenv("ANON_RATE_LIMIT", "60/min"),
        "user": os.getenv("USER_RATE_LIMIT", "300/min"),
        "ai": f"{AI_RATE_LIMIT_PER_MINUTE}/min",
        "device": os.getenv("DEVICE_RATE_LIMIT", "60/min"),
        "campus_ip": os.getenv("CAMPUS_IP_RATE_LIMIT", "300/min"),
    },
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=int(os.getenv("JWT_ACCESS_TOKEN_MINUTES", "60"))),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=int(os.getenv("JWT_REFRESH_TOKEN_DAYS", "7"))),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "UPDATE_LAST_LOGIN": True,
    "AUTH_HEADER_TYPES": ("Bearer",),
}

SPECTACULAR_SETTINGS = {
    "TITLE": "ExamAte API",
    "DESCRIPTION": "University-aware study & mock examination platform API for MAKAUT students.",
    "VERSION": "2.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "SERVE_PERMISSIONS": (
        ["rest_framework.permissions.AllowAny"]
        if DEBUG
        else ["accounts.permissions.IsAdminRole"]
    ),
}

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
USE_REDIS_CACHE = env_bool(
    "USE_REDIS_CACHE",
    not DEBUG and REDIS_URL.startswith(("redis://", "rediss://")) and "localhost" not in REDIS_URL,
)
if USE_REDIS_CACHE:
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.redis.RedisCache",
            "LOCATION": REDIS_URL,
        }
    }
else:
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
            "LOCATION": "examate-local-cache",
        }
    }

# Celery Configuration
CELERY_BROKER_URL = os.getenv("CELERY_BROKER_URL", REDIS_URL)
CELERY_RESULT_BACKEND = os.getenv("CELERY_RESULT_BACKEND", REDIS_URL)
if CELERY_BROKER_URL.startswith("rediss://"):
    CELERY_BROKER_USE_SSL = {"ssl_cert_reqs": ssl.CERT_NONE}
if CELERY_RESULT_BACKEND.startswith("rediss://"):
    CELERY_REDIS_BACKEND_USE_SSL = {"ssl_cert_reqs": ssl.CERT_NONE}
CELERY_TASK_ALWAYS_EAGER = env_bool("CELERY_TASK_ALWAYS_EAGER", False)
CELERY_TASK_EAGER_PROPAGATES = True
CELERY_TASK_TRACK_STARTED = True
CELERY_ACCEPT_CONTENT = ["json"]
CELERY_TASK_SERIALIZER = "json"
CELERY_RESULT_SERIALIZER = "json"
CELERY_TIMEZONE = TIME_ZONE

# File upload, PDF processing & OCR configuration
MAX_UPLOAD_SIZE = int(os.getenv("MAX_UPLOAD_SIZE", str(20 * 1024 * 1024)))
MAX_PDF_PAGES = int(os.getenv("MAX_PDF_PAGES", "300"))
PDF_CHUNK_SIZE = int(os.getenv("PDF_CHUNK_SIZE", "1000"))
PDF_CHUNK_OVERLAP = int(os.getenv("PDF_CHUNK_OVERLAP", "200"))
PDF_MIN_CHARS_PER_PAGE = int(os.getenv("PDF_MIN_CHARS_PER_PAGE", "40"))
OCR_ENABLED = env_bool("OCR_ENABLED", True)
OCR_DPI = int(os.getenv("OCR_DPI", "200"))
CLAMAV_HOST = os.getenv("CLAMAV_HOST", "").strip()
CLAMAV_PORT = int(os.getenv("CLAMAV_PORT", "3310"))
CLAMAV_REQUIRED = env_bool("CLAMAV_REQUIRED", False)

# Docling Structured PDF Ingestion & Chunking (No LLM/hosted embeddings during ingestion)
DOCLING_ENABLED = env_bool("DOCLING_ENABLED", True)
DOCLING_PROFILE = os.getenv("DOCLING_PROFILE", "balanced").strip().lower()
DOCLING_PIPELINE_VERSION = os.getenv("DOCLING_PIPELINE_VERSION", "docling-2-v1").strip()
DOCLING_MAX_FILE_MB = int(os.getenv("DOCLING_MAX_FILE_MB", "100"))
DOCLING_MAX_PAGES = int(os.getenv("DOCLING_MAX_PAGES", "1500"))
DOCLING_DOCUMENT_TIMEOUT_SECONDS = int(os.getenv("DOCLING_DOCUMENT_TIMEOUT_SECONDS", "900"))
DOCLING_WORKER_CONCURRENCY = int(os.getenv("DOCLING_WORKER_CONCURRENCY", "1"))
DOCLING_GENERATE_PICTURE_IMAGES = env_bool("DOCLING_GENERATE_PICTURE_IMAGES", True)
DOCLING_USE_EMBEDDED_PICTURE_IMAGES = env_bool("DOCLING_USE_EMBEDDED_PICTURE_IMAGES", True)
DOCLING_IMAGES_SCALE = float(os.getenv("DOCLING_IMAGES_SCALE", "1.5"))
DOCLING_HEADING_HIERARCHY = env_bool("DOCLING_HEADING_HIERARCHY", True)
DOCLING_REMOTE_SERVICES = env_bool("DOCLING_REMOTE_SERVICES", False)

INGESTION_RETAIN_SOURCE_PDF = env_bool("INGESTION_RETAIN_SOURCE_PDF", False)
INGESTION_ALLOW_URL_IMPORT = env_bool("INGESTION_ALLOW_URL_IMPORT", True)
INGESTION_ALLOW_HTTP_URLS = env_bool("INGESTION_ALLOW_HTTP_URLS", False)
INGESTION_URL_DOMAIN_ALLOWLIST = env_list("INGESTION_URL_DOMAIN_ALLOWLIST", "")
INGESTION_MAX_REDIRECTS = int(os.getenv("INGESTION_MAX_REDIRECTS", "3"))
INGESTION_DOWNLOAD_TIMEOUT_SECONDS = int(os.getenv("INGESTION_DOWNLOAD_TIMEOUT_SECONDS", "120"))
INGESTION_GENERATE_CHUNKS = env_bool("INGESTION_GENERATE_CHUNKS", True)
INGESTION_CHUNK_MAX_TOKENS = int(os.getenv("INGESTION_CHUNK_MAX_TOKENS", "512"))

# Provider-Neutral AI Gateway & RAG Configuration (Backend Only)
AI_DEFAULT_PROVIDER = os.getenv("AI_DEFAULT_PROVIDER", "cloudflare").strip()
AI_ALLOW_UNPAID_GEMINI_FOR_PRIVATE_UPLOADS = env_bool("AI_ALLOW_UNPAID_GEMINI_FOR_PRIVATE_UPLOADS", False)

CLOUDFLARE_ACCOUNT_ID = os.getenv("CLOUDFLARE_ACCOUNT_ID", "").strip()
CLOUDFLARE_AI_TOKEN = os.getenv("CLOUDFLARE_AI_TOKEN", "").strip()
CLOUDFLARE_MODEL = os.getenv("CLOUDFLARE_MODEL", "@cf/meta/llama-3.1-8b-instruct").strip()
CLOUDFLARE_EMBEDDING_MODEL = os.getenv("CLOUDFLARE_EMBEDDING_MODEL", "@cf/baai/bge-base-en-v1.5").strip()
CLOUDFLARE_DAILY_NEURON_BUDGET = int(os.getenv("CLOUDFLARE_DAILY_NEURON_BUDGET", "10000"))

OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "").strip()
OPENROUTER_MODEL = os.getenv("OPENROUTER_MODEL", "openrouter/free").strip()

COHERE_API_KEY = os.getenv("COHERE_API_KEY", "").strip()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip()
GEMINI_EMBEDDING_MODEL = os.getenv("GEMINI_EMBEDDING_MODEL", "gemini-embedding-001").strip()
GEMINI_TIMEOUT_SECONDS = int(os.getenv("GEMINI_TIMEOUT_SECONDS", "45"))

EMBEDDING_MODEL_NAME = os.getenv("EMBEDDING_MODEL_NAME", GEMINI_EMBEDDING_MODEL).strip()
EMBEDDING_MODEL_VERSION = os.getenv("EMBEDDING_MODEL_VERSION", "v1").strip()
EMBEDDING_DIM = int(os.getenv("EMBEDDING_DIM", "768"))

RAG_TOP_K = int(os.getenv("RAG_TOP_K", "6"))
RAG_MIN_SIMILARITY = float(os.getenv("RAG_MIN_SIMILARITY", "0.25"))
CHAT_HISTORY_WINDOW = int(os.getenv("CHAT_HISTORY_WINDOW", "8"))

# Payments (Razorpay)
RAZORPAY_KEY_ID = os.getenv("RAZORPAY_KEY_ID", "").strip()
RAZORPAY_KEY_SECRET = os.getenv("RAZORPAY_KEY_SECRET", "").strip()
RAZORPAY_WEBHOOK_SECRET = os.getenv("RAZORPAY_WEBHOOK_SECRET", "").strip()

# Safe logging without secrets or document contents
USE_JSON_LOGS = env_bool("DJANGO_JSON_LOGS", False)
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "standard": {
            "format": "[%(asctime)s] %(levelname)s %(name)s: %(message)s",
        },
        "json": {
            "()": "config.logging_utils.JsonLogFormatter",
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "json" if USE_JSON_LOGS else "standard",
        },
    },
    "root": {
        "handlers": ["console"],
        "level": os.getenv("DJANGO_LOG_LEVEL", "INFO"),
    },
}
