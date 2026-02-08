"""
Django settings for Vendor Assessment Platform project.
"""
import os
import sys
from pathlib import Path
from datetime import timedelta
import dj_database_url
from decouple import config

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent

# SECURITY WARNING: keep the secret key used in production secret!
SECRET_KEY = config('SECRET_KEY', default='django-insecure-change-this-in-production')

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = config('DEBUG', default=True, cast=bool)

# ALLOWED_HOSTS - domains allowed to access the app
# Default covers localhost, loopback, and the LAN IP hitting the dev server.
# ALLOWED_HOSTS = config( 'ALLOWED_HOSTS', default='*' ).split(',')
# ALLOWED_HOSTS = [host.strip() for host in ALLOWED_HOSTS if host.strip()]
# If wildcard is present (or list ends up empty), allow all hosts.
ALLOWED_HOSTS = ['*']
if not ALLOWED_HOSTS or '*' in ALLOWED_HOSTS:
    ALLOWED_HOSTS = ['*']

# Application definition
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    
    # Third party apps
    'rest_framework',
    'rest_framework_simplejwt',
    'django_otp',
    'django_otp.plugins.otp_totp',
    'encrypted_model_fields',
    'corsheaders',
    'channels',
    
    # Local apps
    'core',
    'organizations',
    'users',
    'notifications',
    'vendors',
    'question_templates',
    'questionnaires',
    'assessments',
    'security_scans',
    'ai_chatbot',
    'audit_logs',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.middleware.gzip.GZipMiddleware',  # Response compression for better performance
    'corsheaders.middleware.CorsMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django_otp.middleware.OTPMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    # Note: XFrameOptionsMiddleware removed - Nginx handles X-Frame-Options header
    # to prevent duplicate headers. See config/nginx-optimized.conf
    # 'django.middleware.clickjacking.XFrameOptionsMiddleware',
    'core.middleware.TenantContextMiddleware',
    'core.middleware.NoCacheMiddleware',  # Prevent browser caching in development
    # Security headers (only in production)
    # 'core.middleware_security.SecurityHeadersMiddleware',  # Uncomment in production
    # Performance monitoring (only in production or when DEBUG=False)
    # 'core.middleware_performance.QueryCountMiddleware',  # Uncomment to enable query monitoring
    # 'core.middleware_performance.SlowQueryMiddleware',  # Uncomment to enable slow query logging
]

ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'

# Database
DATABASES = {
    'default': dj_database_url.config(
        default=config('DATABASE_URL', default='sqlite:///db.sqlite3'),
        conn_max_age=600
    )
}

# SQLite timeout settings to handle database locked errors
if DATABASES['default']['ENGINE'] == 'django.db.backends.sqlite3':
    DATABASES['default']['OPTIONS'] = {
        'timeout': 30,  # Wait up to 30 seconds for database to be available
        'check_same_thread': False,  # Allow multiple threads to access SQLite
    }

# PostgreSQL optimization settings (if using PostgreSQL)
if DATABASES['default']['ENGINE'] == 'django.db.backends.postgresql':
    DATABASES['default']['OPTIONS'] = {
        'connect_timeout': 10,
        'options': '-c statement_timeout=30000'  # 30 second statement timeout
    }
    # Connection pooling settings
    DATABASES['default']['CONN_MAX_AGE'] = 600  # Reuse connections for 10 minutes

# Custom User Model
AUTH_USER_MODEL = 'users.User'

# Password validation
AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]

# Internationalization
LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'UTC'
USE_I18N = True
USE_TZ = True

# Static files (CSS, JavaScript, Images)
STATIC_URL = '/static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'
STATICFILES_DIRS = [BASE_DIR / 'static']

# Static files optimization for production
# Note: Nginx handles static file caching with proper headers (1 year cache)
# ManifestStaticFilesStorage is disabled as Nginx provides cache busting via query strings
# if not DEBUG:
#     STATICFILES_STORAGE = 'django.contrib.staticfiles.storage.ManifestStaticFilesStorage'

# Media files
MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'

# File upload settings
FILE_UPLOAD_MAX_MEMORY_SIZE = 50 * 1024 * 1024  # 50 MB
DATA_UPLOAD_MAX_MEMORY_SIZE = 50 * 1024 * 1024  # 50 MB
DATA_UPLOAD_MAX_NUMBER_FIELDS = 10000  # Increase to handle multiple file uploads

# Default primary key field type
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# REST Framework settings
REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': (
        'rest_framework_simplejwt.authentication.JWTAuthentication',
    ),
    'DEFAULT_PERMISSION_CLASSES': (
        'rest_framework.permissions.IsAuthenticated',
    ),
    'DEFAULT_PAGINATION_CLASS': 'rest_framework.pagination.PageNumberPagination',
    'PAGE_SIZE': 20,
    'PAGE_SIZE_QUERY_PARAM': 'page_size',
    'MAX_PAGE_SIZE': 100,  # Maximum items per page to prevent abuse
    'DEFAULT_RENDERER_CLASSES': (
        'rest_framework.renderers.JSONRenderer',
    ),
    'DEFAULT_THROTTLE_CLASSES': [
        'rest_framework.throttling.AnonRateThrottle',
        'rest_framework.throttling.UserRateThrottle'
    ],
    'DEFAULT_THROTTLE_RATES': {
        'anon': '200/hour',  # Anonymous users: 200 requests per hour (increased for questionnaire submissions)
        'user': '1000/hour',  # Authenticated users: 1000 requests per hour
    },
}

# JWT Settings
SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': timedelta(minutes=60),  # Increased from 15 to 60 minutes for testing
    'REFRESH_TOKEN_LIFETIME': timedelta(days=7),
    'ROTATE_REFRESH_TOKENS': True,
    'BLACKLIST_AFTER_ROTATION': True,
    'ALGORITHM': 'HS256',
    'SIGNING_KEY': SECRET_KEY,
    'AUTH_HEADER_TYPES': ('Bearer',),
}

# Encryption settings
FIELD_ENCRYPTION_KEY = config('FIELD_ENCRYPTION_KEY', default='')

# Email configuration
EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
EMAIL_HOST = config('EMAIL_HOST', default='smtp.gmail.com')
EMAIL_PORT = config('EMAIL_PORT', default=587, cast=int)
EMAIL_USE_TLS = config('EMAIL_USE_TLS', default=True, cast=bool)
EMAIL_HOST_USER = config('EMAIL_HOST_USER', default='')
EMAIL_HOST_PASSWORD = config('EMAIL_HOST_PASSWORD', default='')
DEFAULT_FROM_EMAIL = config('DEFAULT_FROM_EMAIL', default=EMAIL_HOST_USER)
# Base URL for email links (invitations, questionnaires, etc.)
# Change this to your domain/IP when deploying
EMAIL_BASE_URL = config('EMAIL_BASE_URL', default='http://localhost:8000')
# Use async email sending (requires Redis/Celery). Set to False for development without Redis
EMAIL_ASYNC_SEND = config('EMAIL_ASYNC_SEND', default=False, cast=bool)

# MFA Configuration
# Set to True to enable mandatory MFA for Organization Admin and Simple User roles
# Set to False to disable MFA requirement
MFA_ENABLED = config('MFA_ENABLED', default=True, cast=bool)

# Redis Configuration for Caching
# On Windows, always use localhost even with Docker (Docker containers are accessible via localhost)
USE_DOCKER_REDIS = config('USE_DOCKER_REDIS', default=False, cast=bool)
if sys.platform == 'win32':
    # Windows: Docker containers are accessible via localhost
    REDIS_HOST = 'localhost'
else:
    # Linux: Use 'redis' hostname if using Docker, otherwise 'localhost'
    REDIS_HOST = 'redis' if USE_DOCKER_REDIS else 'localhost'
REDIS_PORT = config('REDIS_PORT', default=6379, cast=int)
REDIS_DB = config('REDIS_DB', default=0, cast=int)

# Cache Configuration - Use Redis for caching with fallback to local memory
import redis
from django.core.cache.backends.locmem import LocMemCache

# Test Redis connection
REDIS_AVAILABLE = False
try:
    redis_client = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, db=REDIS_DB, socket_connect_timeout=2)
    redis_client.ping()
    REDIS_AVAILABLE = True
except:
    REDIS_AVAILABLE = False

if REDIS_AVAILABLE:
    # Use Redis cache
    CACHES = {
        'default': {
            'BACKEND': 'django_redis.cache.RedisCache',
            'LOCATION': f'redis://{REDIS_HOST}:{REDIS_PORT}/{REDIS_DB}',
            'OPTIONS': {
                'CLIENT_CLASS': 'django_redis.client.DefaultClient',
                'SOCKET_CONNECT_TIMEOUT': 5,
                'SOCKET_TIMEOUT': 5,
                'CONNECTION_POOL_KWARGS': {
                    'max_connections': 50,
                    'retry_on_timeout': True,
                },
                'COMPRESSOR': 'django_redis.compressors.zlib.ZlibCompressor',
                'IGNORE_EXCEPTIONS': False,  # Fail fast if Redis has issues
            },
            'KEY_PREFIX': 'vendor_assessment',
            'TIMEOUT': 300,  # Default cache timeout: 5 minutes
            'VERSION': 1,
        }
    }
else:
    # Fallback to local memory cache if Redis is not available
    # Note: This is per-process, so won't work across multiple workers
    CACHES = {
        'default': {
            'BACKEND': 'django.core.cache.backends.locmem.LocMemCache',
            'LOCATION': 'vendor-assessment-cache',
            'TIMEOUT': 300,
            'OPTIONS': {
                'MAX_ENTRIES': 1000
            }
        }
    }

# Celery Configuration
# Use different Redis DB for Celery (DB 1) vs Cache (DB 0)
CELERY_BROKER_URL = config('CELERY_BROKER_URL', default=f'redis://{REDIS_HOST}:{REDIS_PORT}/1')
CELERY_RESULT_BACKEND = config('CELERY_RESULT_BACKEND', default=f'redis://{REDIS_HOST}:{REDIS_PORT}/1')
CELERY_ACCEPT_CONTENT = ['json']
CELERY_TASK_SERIALIZER = 'json'
CELERY_RESULT_SERIALIZER = 'json'
CELERY_TIMEZONE = TIME_ZONE

# Task Execution Settings
CELERY_TASK_TRACK_STARTED = True  # Track when tasks start
CELERY_TASK_SEND_SENT_EVENT = True  # Send events for monitoring
CELERY_WORKER_SEND_TASK_EVENTS = True  # Send task events
CELERY_TASK_TIME_LIMIT = 90 * 60  # 90 minutes hard limit (for long-running scans)
CELERY_TASK_SOFT_TIME_LIMIT = 85 * 60  # 85 minutes soft limit (warns before hard limit)
CELERY_TASK_ACKS_LATE = True  # Acknowledge tasks after completion (prevents task loss)
CELERY_TASK_REJECT_ON_WORKER_LOST = True  # Reject tasks if worker dies unexpectedly

# Worker Settings
CELERY_WORKER_PREFETCH_MULTIPLIER = 1  # Reduced to 1 for long-running tasks (prevents task hoarding)
CELERY_WORKER_MAX_TASKS_PER_CHILD = 50  # Restart workers after 50 tasks to prevent memory leaks
CELERY_WORKER_DISABLE_RATE_LIMITS = False  # Enable rate limits for task execution

# Retry Settings
CELERY_TASK_DEFAULT_RETRY_DELAY = 60  # Default retry delay: 1 minute
CELERY_TASK_MAX_RETRIES = 3  # Maximum retries for failed tasks
CELERY_TASK_IGNORE_RESULT = False  # Keep results for monitoring and debugging
CELERY_RESULT_EXPIRES = 3600  # Results expire after 1 hour (reduce Redis memory usage)

# Task Routing and Prioritization
CELERY_TASK_ROUTES = {
    'security_scans.tasks.*': {'queue': 'scans', 'priority': 5},  # High priority for security scans
    'notifications.tasks.*': {'queue': 'notifications', 'priority': 3},  # Medium priority for emails
    'questionnaires.tasks.*': {'queue': 'questionnaires', 'priority': 3},  # Medium priority for reminders
    'ai_chatbot.tasks.*': {'queue': 'default', 'priority': 4},  # Medium-high priority for AI generation
}
CELERY_TASK_DEFAULT_QUEUE = 'default'
CELERY_TASK_DEFAULT_EXCHANGE = 'tasks'
CELERY_TASK_DEFAULT_ROUTING_KEY = 'default'

# Celery Beat Schedule
from celery.schedules import crontab
CELERY_BEAT_SCHEDULE = {
    'send-questionnaire-deadline-reminders': {
        'task': 'questionnaires.tasks.send_deadline_reminders',
        'schedule': crontab(hour=9, minute=0),  # Run daily at 9:00 AM
    },
    'check-reassessment-due': {
        'task': 'assessments.tasks.check_reassessment_due',
        'schedule': crontab(hour=9, minute=0),  # Run daily at 9:00 AM
    },
}

# Django Channels Configuration (removed - WebSocket support disabled)
# ASGI_APPLICATION = 'config.asgi.application'

# Windows compatibility: Use 'solo' pool on Windows (prefork doesn't work on Windows)
CELERY_BROKER_CONNECTION_RETRY_ON_STARTUP = True  # Retry connection on startup
if sys.platform == 'win32':
    CELERY_WORKER_POOL = 'solo'  # Single process pool for Windows
    CELERY_WORKER_CONCURRENCY = 1  # Single worker on Windows
else:
    CELERY_WORKER_POOL = 'prefork'  # Use prefork on Linux/Mac

# CORS settings
# In development, allow all localhost origins for easier development
if DEBUG:
    CORS_ALLOWED_ORIGINS = [
        'http://localhost:8000',
        'http://127.0.0.1:8000',
        'http://localhost:3000',  # In case you add a separate frontend dev server
        'http://127.0.0.1:3000',
    ]
    CORS_ALLOW_ALL_ORIGINS = False  # Still restrict to known origins
else:
    # Production: Use configured origins
    cors_origins = config('CORS_ALLOWED_ORIGINS', default='http://localhost:8000').split(',')
    CORS_ALLOWED_ORIGINS = [origin.strip() for origin in cors_origins]
CORS_ALLOW_CREDENTIALS = True
CORS_ALLOW_HEADERS = [
    'accept',
    'accept-encoding',
    'authorization',
    'content-type',
    'dnt',
    'origin',
    'user-agent',
    'x-csrftoken',
    'x-requested-with',
]

# Security settings (for production)
if not DEBUG:
    # HTTPS Security
    SECURE_SSL_REDIRECT = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    
    # Note: HSTS, X-Frame-Options, X-Content-Type-Options, CSP are handled by Nginx
    # to avoid duplicate headers. See config/nginx-optimized.conf
    # DO NOT enable these here as Nginx already sets them:
    # SECURE_HSTS_SECONDS = 31536000
    # SECURE_HSTS_INCLUDE_SUBDOMAINS = True  
    # SECURE_HSTS_PRELOAD = True
    # SECURE_BROWSER_XSS_FILTER = True
    # SECURE_CONTENT_TYPE_NOSNIFF = True
    # X_FRAME_OPTIONS = 'DENY'
    # SECURE_REFERRER_POLICY = 'strict-origin-when-cross-origin'
    
    # Session Security
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_AGE = 86400  # 24 hours
    SESSION_SAVE_EVERY_REQUEST = False
    
    # CSRF Protection
    CSRF_COOKIE_HTTPONLY = True
    CSRF_USE_SESSIONS = False
    CSRF_COOKIE_AGE = 86400  # 24 hours

# Logging Configuration
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'verbose': {
            'format': '{levelname} {asctime} {module} {funcName} {lineno} {message}',
            'style': '{',
            'datefmt': '%Y-%m-%d %H:%M:%S',
        },
        'simple': {
            'format': '{levelname} {message}',
            'style': '{',
        },
    },
    'filters': {
        'require_debug_false': {
            '()': 'django.utils.log.RequireDebugFalse',
        },
    },
    'handlers': {
        'console': {
            'class': 'logging.StreamHandler',
            'formatter': 'verbose',
        },
        'file': {
            'class': 'logging.handlers.RotatingFileHandler',
            'filename': BASE_DIR / 'logs' / 'django.log',
            'maxBytes': 1024 * 1024 * 10,  # 10 MB
            'backupCount': 5,
            'formatter': 'verbose',
        },
        'error_file': {
            'class': 'logging.handlers.RotatingFileHandler',
            'filename': BASE_DIR / 'logs' / 'errors.log',
            'maxBytes': 1024 * 1024 * 10,  # 10 MB
            'backupCount': 5,
            'formatter': 'verbose',
            'level': 'ERROR',
        },
    },
    'root': {
        'handlers': ['console', 'file'] if not DEBUG else ['console'],
        'level': 'INFO',
    },
    'loggers': {
        'django': {
            'handlers': ['console', 'file'] if not DEBUG else ['console'],
            'level': config('DJANGO_LOG_LEVEL', default='INFO'),
            'propagate': False,
        },
        'django.request': {
            'handlers': ['error_file', 'console'] if not DEBUG else ['console'],
            'level': 'ERROR',
            'propagate': False,
        },
        'django.security': {
            'handlers': ['error_file', 'console'] if not DEBUG else ['console'],
            'level': 'WARNING',
            'propagate': False,
        },
        # Suppress Redis connection errors when Redis is not running (development mode)
        'redis': {
            'handlers': ['console'],
            'level': 'CRITICAL',  # Only show critical errors, suppress connection retry messages
            'propagate': False,
        },
        'celery': {
            'handlers': ['console', 'file'] if not DEBUG else ['console'],
            'level': 'WARNING',  # Only show warnings and errors
            'propagate': False,
        },
        'security_scans': {
            'handlers': ['console', 'file'] if not DEBUG else ['console'],
            'level': 'INFO',  # Show info level for scan service
            'propagate': False,
        },
        'performance': {
            'handlers': ['console', 'file'] if not DEBUG else ['console'],
            'level': 'WARNING',  # Log slow queries and performance issues
            'propagate': False,
        },
        'django.db.backends': {
            'handlers': ['console'],
            'level': 'WARNING',  # Only log slow queries, not all queries
            'propagate': False,
        },
        'ai_chatbot': {
            'handlers': ['console', 'file'] if not DEBUG else ['console'],
            'level': 'INFO',
            'propagate': False,
        },
    },
}

# Create logs directory if it doesn't exist
import os
logs_dir = BASE_DIR / 'logs'
if not os.path.exists(logs_dir):
    os.makedirs(logs_dir, exist_ok=True)

# AI Template Generator Configuration
# Provider: 'ollama_cloud' (fast), 'groq' (fastest, free), 'ollama' (local - slow)
AI_PROVIDER = config('AI_PROVIDER', default='ollama_cloud')  # Using Ollama Cloud
AI_TEMPLATE_GENERATOR_ENABLED = config('AI_TEMPLATE_GENERATOR_ENABLED', default=True, cast=bool)

# Ollama Cloud Configuration (Your API key from ollama.com/settings/keys)
OLLAMA_CLOUD_API_KEY = config('OLLAMA_CLOUD_API_KEY', default='')
OLLAMA_CLOUD_API_URL = config('OLLAMA_CLOUD_API_URL', default='https://ollama.com/api/chat')
OLLAMA_CLOUD_MODEL = config('OLLAMA_CLOUD_MODEL', default='deepseek-v3.1:671b')  # Powerful 671B model

# Local Ollama Configuration (fallback - slow on CPU)
OLLAMA_BASE_URL = config('OLLAMA_BASE_URL', default='http://localhost:11434')
OLLAMA_MODEL = config('OLLAMA_MODEL', default='llama3.2:3b')

# Groq Cloud API Configuration (alternative - fastest, free)
GROQ_API_KEY = config('GROQ_API_KEY', default='')
GROQ_API_URL = config('GROQ_API_URL', default='https://api.groq.com/openai/v1/chat/completions')
GROQ_MODEL = config('GROQ_MODEL', default='llama-3.1-70b-versatile')
