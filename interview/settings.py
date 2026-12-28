import os
from pathlib import Path

import dj_database_url
from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / '.env')


def env_list(name):
    return [item.strip() for item in os.getenv(name, '').split(',') if item.strip()]


def secret(name, folder=Path('/etc/secrets'), also=None):
    """An environment variable, or one of Render's secret files: a file named after it, or one that holds NAME=value.

    also is another file name to accept, whatever its capitals, spaces or ending.
    """
    if value := os.getenv(name, '').strip():
        return value
    for file in sorted(f for f in folder.glob('*') if f.is_file()):
        text = file.read_text(errors='ignore').strip()
        for line in text.splitlines():
            key, equals, value = line.partition('=')
            if equals and key.strip() == name:
                return value.strip().strip('"\'')
        plain = ''.join(c for c in file.stem.lower() if c.isalpha())
        if (name.split('_')[0] in file.name.upper() or plain == also) and text and len(text.split()) == 1:
            return text
    return ''


# Render sets RENDER by itself. Debug pages show settings to strangers, so they stay off there whatever DEBUG says.
DEBUG = os.getenv('DEBUG', 'False').lower() == 'true' and os.getenv('RENDER') != 'true'

SECRET_KEY = os.getenv('SECRET_KEY')
if not SECRET_KEY:
    if not DEBUG:
        raise ImproperlyConfigured('Set SECRET_KEY before running with DEBUG off.')
    SECRET_KEY = 'local-development-only-not-for-production-use'

ALLOWED_HOSTS = ['localhost', '127.0.0.1', *env_list('ALLOWED_HOSTS')]
CSRF_TRUSTED_ORIGINS = env_list('CSRF_TRUSTED_ORIGINS')
if render_host := os.getenv('RENDER_EXTERNAL_HOSTNAME'):
    ALLOWED_HOSTS.append(render_host)
    CSRF_TRUSTED_ORIGINS.append(f'https://{render_host}')

GEMINI_API_KEY = secret('GEMINI_API_KEY', also='apikey')
# The free plan counts each model separately, so the next one takes over when one runs out for the day
GEMINI_MODELS = [m.strip() for m in (os.getenv('GEMINI_MODELS') or 'gemini-3.1-flash-lite,gemini-3.8-flash').split(',')]

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'mock',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

AUTHENTICATION_BACKENDS = ['django.contrib.auth.backends.ModelBackend']

# Google sign-in turns on by itself when both keys are set.
SOCIAL_AUTH_GOOGLE_OAUTH2_KEY = os.getenv('GOOGLE_OAUTH2_CLIENT_ID', '')
SOCIAL_AUTH_GOOGLE_OAUTH2_SECRET = os.getenv('GOOGLE_OAUTH2_CLIENT_SECRET', '')
GOOGLE_SIGN_IN = bool(SOCIAL_AUTH_GOOGLE_OAUTH2_KEY and SOCIAL_AUTH_GOOGLE_OAUTH2_SECRET)
if GOOGLE_SIGN_IN:
    INSTALLED_APPS.append('social_django')
    AUTHENTICATION_BACKENDS.append('social_core.backends.google.GoogleOAuth2')
    MIDDLEWARE.append('social_django.middleware.SocialAuthExceptionMiddleware')
    SOCIAL_AUTH_LOGIN_ERROR_URL = 'login'

ROOT_URLCONF = 'interview.urls'
WSGI_APPLICATION = 'interview.wsgi.application'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'mock.context.site',
            ],
        },
    },
]

DATABASES = {
    'default': dj_database_url.config(
        default=f"sqlite:///{BASE_DIR / 'db.sqlite3'}",
        conn_max_age=600,
        conn_health_checks=True,
    )
}

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': f'django.contrib.auth.password_validation.{name}'}
    for name in (
        'UserAttributeSimilarityValidator',
        'MinimumLengthValidator',
        'CommonPasswordValidator',
        'NumericPasswordValidator',
    )
]
LOGIN_URL = 'login'
LOGIN_REDIRECT_URL = 'history'
LOGOUT_REDIRECT_URL = 'landing'

LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'Asia/Kathmandu'
USE_I18N = True
USE_TZ = True

STATIC_URL = 'static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'
STATICFILES_DIRS = [BASE_DIR / 'static']
STORAGES = {
    'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
    'staticfiles': {
        'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'
        if DEBUG
        else 'whitenoise.storage.CompressedManifestStaticFilesStorage'
    },
}

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
    SECURE_SSL_REDIRECT = os.getenv('SECURE_SSL_REDIRECT', 'True').lower() == 'true'
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = 60 * 60 * 24 * 30

LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'handlers': {'console': {'class': 'logging.StreamHandler'}},
    'root': {'handlers': ['console'], 'level': 'INFO'},
}
