import os

SECRET_KEY = "test-secret-key-not-for-production"
INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.contenttypes",
    "django.contrib.auth",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django_runtime_settings",
]
if os.environ.get("DATABASE_URL_POSTGRES"):
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": os.environ.get("PGDATABASE", "runtime_settings"),
            "USER": os.environ.get("PGUSER", "postgres"),
            "PASSWORD": os.environ.get("PGPASSWORD", "postgres"),
            "HOST": os.environ.get("PGHOST", "localhost"),
            "PORT": os.environ.get("PGPORT", "5432"),
        }
    }
else:
    DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}}
CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
ROOT_URLCONF = "tests.urls"
MIDDLEWARE = [
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
]
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ]
        },
    }
]
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
USE_TZ = True

RUNTIME_SETTINGS = {
    "PESOS": {
        "default": {"cursos": 1.0, "cnes": 1.0, "cidade": 0.25},
        "schema": {"type": "object", "additionalProperties": {"type": "number", "minimum": 0}},
        "description": "Pesos da sugestão de contatos",
        "group": "Sugestões",
        "env": "TEST_PESOS",
    },
    "LIMIAR": {"default": 0.7, "type": float, "schema": {"minimum": 0, "maximum": 1}, "group": "IA"},
    "MAX_SUGESTOES": {"default": 10, "validators": ["tests.validators.positivo"], "env": True},
    "ATIVO": {"default": True},
    "MODO": {"default": "rapido", "schema": {"type": "string", "enum": ["rapido", "preciso"]}},
    "NOME": {"default": "Sabiá"},
    "LISTA": {"default": ["a", "b"], "schema": {"type": "array", "items": {"type": "string"}}},
}
RUNTIME_SETTINGS.update(
    {
        "TOKEN": {"default": "", "type": str, "secret": "reveal", "env": "TEST_TOKEN", "group": "Segredos"},
        "CHAVE": {"default": "", "type": str, "secret": "write_only", "group": "Segredos"},
    }
)
