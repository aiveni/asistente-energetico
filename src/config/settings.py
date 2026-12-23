"""Configura Django, el entorno local y los recursos de la raíz del repositorio."""
import os
from pathlib import Path
from dotenv import load_dotenv
from django.core.exceptions import ImproperlyConfigured
# settings.py está en src/config; los recursos compartidos siguen en la raíz.
BASE_DIR = Path(__file__).resolve().parents[2]

load_dotenv(BASE_DIR / ".env", override=False)


# Quick-start development settings - unsuitable for production
# See https://docs.djangoproject.com/en/6.1/howto/deployment/checklist/

# Solo el texto "true" activa el modo de desarrollo.
DEBUG = os.environ.get("DJANGO_DEBUG", "false").strip().lower() == "true"

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "").strip()
if not SECRET_KEY:
    raise ImproperlyConfigured("Falta la variable DJANGO_SECRET_KEY.")

# Convertimos una cadena separada por comas en una lista de dominios.
ALLOWED_HOSTS = [
    host.strip()
    for host in os.environ.get("DJANGO_ALLOWED_HOSTS", "").split(",")
    if host.strip()
]

if not DEBUG and not ALLOWED_HOSTS:
    raise ImproperlyConfigured(
        "Define DJANGO_ALLOWED_HOSTS cuando DJANGO_DEBUG sea false."
    )

# Solo en el servidor publicado: la web va siempre por HTTPS. En local y en las
# pruebas se queda apagado, porque runserver y el cliente de pruebas usan http.
HTTPS = os.environ.get("DJANGO_HTTPS", "false").strip().lower() == "true"
if HTTPS:
    # Las cookies de sesión y CSRF solo viajan cifradas.
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    # El navegador recuerda un día que solo debe entrar por HTTPS.
    SECURE_HSTS_SECONDS = 24 * 60 * 60
    # Los formularios que llegan por https desde nuestros dominios son de confianza.
    CSRF_TRUSTED_ORIGINS = [f"https://{host}" for host in ALLOWED_HOSTS]


# Application definition

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'web.apps.ConfiguracionWeb',
    'energia.apps.EnergiaConfig',
    'asistente.apps.ConfiguracionAsistente',
    'cuentas.apps.ConfiguracionCuentas',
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

ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / "templates"],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'

# Busca las pruebas de las apps en src al ejecutar manage.py test desde la raíz.
TEST_RUNNER = "config.test_runner.DescubridorPruebas"

# Se define antes de crear tablas para que las relaciones usen este usuario.
AUTH_USER_MODEL = "cuentas.Usuario"
LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "web:portada"
LOGOUT_REDIRECT_URL = "web:portada"


# Database
# https://docs.djangoproject.com/en/6.1/ref/settings/#databases

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'db.sqlite3',
    }
}


# Password validation
# https://docs.djangoproject.com/en/6.1/ref/settings/#auth-password-validators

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
# https://docs.djangoproject.com/en/6.1/topics/i18n/

LANGUAGE_CODE = 'es'

TIME_ZONE = 'Europe/Madrid'

USE_I18N = True

USE_TZ = True


# Caché local por proceso para reutilizar precios; se vacía al reiniciar el servidor.
CACHES = {
    'default': {
        'BACKEND': 'django.core.cache.backends.locmem.LocMemCache',
        'LOCATION': 'energia-precios-local',
    }
}

# Política inicial de desarrollo: cinco minutos desde la descarga, sin renovación al leer.
PRECIOS_CACHE_TIMEOUT = 5 * 60


# Static files (CSS, JavaScript, Images)
# https://docs.djangoproject.com/en/6.1/howto/static-files/

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

STORAGES = {
    "default": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
    },
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage",
    },
}


# Email
# https://docs.djangoproject.com/en/6.1/topics/email/#topic-email-configuration

MAILERS = {
    'default': {
        'BACKEND': 'django.core.mail.backends.console.EmailBackend',
    },
}


# Avisos de check --deploy que no aplican a esta web:
# - mail.E001: no envía correos (tampoco para recuperar contraseña).
# - security.W008: la redirección a HTTPS la hace el alojamiento («Force HTTPS»
#   en PythonAnywhere), no Django.
# - security.W005 y W021: vive en un subdominio de pythonanywhere.com, así que no
#   puede incluir otros subdominios en HSTS ni pedir la lista de precarga.
SILENCED_SYSTEM_CHECKS = ["mail.E001", "security.W008", "security.W005", "security.W021"]
