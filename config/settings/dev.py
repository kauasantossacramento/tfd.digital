from .base import *  # noqa: F401,F403

DEBUG = True

EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"

# Em dev sem Redis, tarefas Celery rodam de forma síncrona no processo web.
CELERY_TASK_ALWAYS_EAGER = True

# Manifest de estáticos exige collectstatic; em dev serve direto do disco.
STORAGES["staticfiles"] = {  # noqa: F405
    "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
}
