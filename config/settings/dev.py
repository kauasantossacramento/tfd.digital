import importlib.util

from .base import *  # noqa: F401,F403

DEBUG = True

# django-extensions só em dev: dá o comando `runserver_plus`, que serve
# HTTPS de verdade com um certificado já pronto (--cert-file/--key-file) —
# usado para testar a intranet local por HTTPS (mkcert), sem precisar de
# nginx/proxy reverso só para isso. Nunca entra em produção (settings/prod.py
# não importa daqui). Opcional (só em requirements-dev.txt): o CI, por
# exemplo, roda com settings.dev mas só instala requirements.txt — sem essa
# checagem, o app quebraria por não ter o pacote instalado.
if importlib.util.find_spec("django_extensions") is not None:
    INSTALLED_APPS += ["django_extensions"]  # noqa: F405

EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"

# Em dev sem Redis, tarefas Celery rodam de forma síncrona no processo web.
CELERY_TASK_ALWAYS_EAGER = True

# Manifest de estáticos exige collectstatic; em dev serve direto do disco.
STORAGES["staticfiles"] = {  # noqa: F405
    "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
}
