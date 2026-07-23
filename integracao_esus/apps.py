from django.apps import AppConfig


class IntegracaoEsusConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "integracao_esus"

    def ready(self):
        from . import signals
        signals.conectar()
