from django.contrib import admin

from .models import LogIntegracao


@admin.register(LogIntegracao)
class LogIntegracaoAdmin(admin.ModelAdmin):
    list_display = ("solicitacao", "status", "tentativas", "atualizado_em")
    list_filter = ("status",)
    readonly_fields = (
        "solicitacao", "status", "tentativas", "payload_enviado",
        "resposta_recebida", "ultimo_erro", "criado_em", "atualizado_em",
    )

    def has_add_permission(self, request):
        return False
