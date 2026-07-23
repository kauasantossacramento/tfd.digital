"""
Settings base do TFD.Digital — compartilhado por todas as instâncias municipais.

Tudo que varia por município vem do `.env` (infraestrutura/segredos) ou de
`ConfiguracaoInstitucional` (identidade visual/textos) — nunca hardcoded aqui.
"""
from pathlib import Path

import environ
from celery.schedules import crontab

BASE_DIR = Path(__file__).resolve().parent.parent.parent

env = environ.Env(
    DEBUG=(bool, False),
    ALLOWED_HOSTS=(list, ["localhost", "127.0.0.1"]),
    REDIS_URL=(str, "redis://localhost:6379/0"),
)
environ.Env.read_env(BASE_DIR / ".env")

SECRET_KEY = env("SECRET_KEY", default="inseguro-somente-para-dev")
DEBUG = env("DEBUG")
ALLOWED_HOSTS = env("ALLOWED_HOSTS")

# Chave de criptografia dos campos sensíveis em repouso (Fase 9, seção 2.4
# — CPF/CNS/RG nunca em texto plano no banco). Gerar uma por município com
# `Fernet.generate_key()` e nunca reaproveitar entre instâncias; o valor
# abaixo só existe para dev/test funcionarem prontos, sem configuração.
FIELD_ENCRYPTION_KEY = env(
    "FIELD_ENCRYPTION_KEY", default="tB0zWukVncdh9f9p75etihhb9xwWfWmX_44nCqr1mEs=")

# Versão do build (Fase 11) — o pipeline de CI/CD passa o SHA do commit
# como build-arg do Docker; sem isso (dev local), cai em "dev". Usado só
# para versionar o cache do Service Worker (sw.js) — cada deploy troca o
# nome do cache, forçando o navegador a buscar os assets novos.
APP_VERSION = env("APP_VERSION", default="dev")

# ---------------------------------------------------------------------------
# Apps
# ---------------------------------------------------------------------------
DJANGO_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
]

THIRD_PARTY_APPS = [
    # Métricas para o Prometheus/Grafana central da KS TEC (Fase 11) — expõe
    # /metrics, com latência, contagem de requisições e saúde de conexões.
    "django_prometheus",
]

PROJECT_APPS = [
    "core",
    "tenant_config",
    "accounts",
    "pacientes",
    "solicitacoes",
    "agenda",
    "notificacoes",
    "integracao_esus",
    "ia_assistente",
    "auditoria",
    "dashboard",
]

INSTALLED_APPS = DJANGO_APPS + THIRD_PARTY_APPS + PROJECT_APPS

MIDDLEWARE = [
    # django-prometheus exige estar primeiro (before) e último (after) na
    # lista, para medir a requisição inteira, com toda a stack no meio.
    "django_prometheus.middleware.PrometheusBeforeMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "core.middleware.AceiteLGPDMiddleware",
    "django_prometheus.middleware.PrometheusAfterMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                # Injeta cores/logo/textos do município em todos os templates
                "tenant_config.context_processors.configuracao_institucional",
                "tenant_config.context_processors.firebase_web_config",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

# ---------------------------------------------------------------------------
# Banco de dados
# ---------------------------------------------------------------------------
DATABASES = {
    "default": env.db("DATABASE_URL", default=f"sqlite:///{BASE_DIR / 'db.sqlite3'}"),
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ---------------------------------------------------------------------------
# Autenticação
# ---------------------------------------------------------------------------
AUTH_USER_MODEL = "accounts.Usuario"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LOGIN_URL = "entrar"
LOGIN_REDIRECT_URL = "home"
LOGOUT_REDIRECT_URL = "home"

# ---------------------------------------------------------------------------
# Internacionalização
# ---------------------------------------------------------------------------
LANGUAGE_CODE = "pt-br"
TIME_ZONE = "America/Bahia"
USE_I18N = True
USE_TZ = True

# ---------------------------------------------------------------------------
# Estáticos e mídia
# ---------------------------------------------------------------------------
STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}

MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"

# ---------------------------------------------------------------------------
# E-mail (Fase 6). SMTP de verdade só em prod.py; aqui fica só o remetente
# padrão, para dev/test não caírem no genérico "webmaster@localhost" do Django.
# ---------------------------------------------------------------------------
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", default="nao-responda@tfd.digital")

# ---------------------------------------------------------------------------
# Celery / Redis
# ---------------------------------------------------------------------------
REDIS_URL = env("REDIS_URL")
CELERY_BROKER_URL = REDIS_URL
CELERY_RESULT_BACKEND = REDIS_URL
CELERY_TASK_ALWAYS_EAGER = False
CELERY_TIMEZONE = TIME_ZONE

# Agendamento de tarefas periódicas (requer um processo `celery beat` à
# parte — ver docker-compose.yml). Sem esse processo rodando, nada aqui
# executa sozinho; use `python manage.py concluir_viagens_vencidas` para
# testar/operar manualmente enquanto isso.
CELERY_BEAT_SCHEDULE = {
    "concluir-viagens-vencidas-diariamente": {
        "task": "agenda.tasks.concluir_viagens_vencidas_task",
        "schedule": crontab(hour=3, minute=0),
    },
    "gerar-ocorrencias-recorrentes-diariamente": {
        "task": "agenda.tasks.gerar_ocorrencias_recorrentes_task",
        "schedule": crontab(hour=3, minute=15),
    },
    "lembrete-viagens-amanha-diariamente": {
        "task": "agenda.tasks.enviar_lembretes_viagens_amanha_task",
        "schedule": crontab(hour=18, minute=0),
    },
}

# ---------------------------------------------------------------------------
# IA — Assistente (Fase 7). Chave jamais exposta ao frontend.
# ---------------------------------------------------------------------------
GEMINI_API_KEY = env("GEMINI_API_KEY", default="")
GEMINI_MODEL = env("GEMINI_MODEL", default="gemini-flash-latest")

# ---------------------------------------------------------------------------
# Integração e-SUS APS (Fase 10). Sem ESUS_API_URL configurado, o envio
# simplesmente não acontece (mesmo padrão no-op de GEMINI_API_KEY/Firebase)
# — nenhum município é obrigado a ter essa integração ligada.
# ---------------------------------------------------------------------------
ESUS_API_URL = env("ESUS_API_URL", default="")
ESUS_API_TOKEN = env("ESUS_API_TOKEN", default="")

# ---------------------------------------------------------------------------
# Firebase — notificações push (lembretes de viagem, retorno da Secretaria).
#
# ONDE COLOCAR AS CHAVES (arquivo `.env` de cada instância/município):
#   1. FIREBASE_CREDENTIALS_PATH — caminho para o JSON da conta de serviço,
#      baixado em: Console do Firebase > Configurações do projeto >
#      Contas de serviço > Gerar nova chave privada. Usado só no servidor
#      (backend) para ENVIAR push via firebase-admin; nunca vai ao navegador.
#   2. FIREBASE_WEB_API_KEY / FIREBASE_AUTH_DOMAIN / FIREBASE_PROJECT_ID /
#      FIREBASE_MESSAGING_SENDER_ID / FIREBASE_APP_ID — em Console do
#      Firebase > Configurações do projeto > Seus apps > app Web (</>) >
#      "SDK setup and configuration". Estes SIM são expostos ao navegador
#      (é assim que o Firebase Web funciona) — não são segredos de servidor.
#   3. FIREBASE_VAPID_KEY — em Configurações do projeto > Cloud Messaging >
#      "Web Push certificates" > gerar par de chaves. Necessária para o
#      navegador solicitar o token de notificação (getToken).
#
# Sem FIREBASE_CREDENTIALS_PATH configurado, o envio de push é um no-op
# silencioso (ver notificacoes/push.py) — o resto do sistema funciona normal.
# Sem as chaves web configuradas, o botão "Ativar notificações" simplesmente
# não aparece no painel (ver context processor `tenant_config`).
# ---------------------------------------------------------------------------
FIREBASE_CREDENTIALS_PATH = env("FIREBASE_CREDENTIALS_PATH", default="")
FIREBASE_WEB_CONFIG = {
    "apiKey": env("FIREBASE_WEB_API_KEY", default=""),
    "authDomain": env("FIREBASE_AUTH_DOMAIN", default=""),
    "projectId": env("FIREBASE_PROJECT_ID", default=""),
    "messagingSenderId": env("FIREBASE_MESSAGING_SENDER_ID", default=""),
    "appId": env("FIREBASE_APP_ID", default=""),
}
FIREBASE_VAPID_KEY = env("FIREBASE_VAPID_KEY", default="")

# ---------------------------------------------------------------------------
# Sessão — expiração por inatividade (LGPD, computadores compartilhados)
# ---------------------------------------------------------------------------
SESSION_COOKIE_AGE = env.int("SESSION_COOKIE_AGE", default=60 * 30)
SESSION_SAVE_EVERY_REQUEST = True
