from django.contrib import admin

from .models import Notificacao


@admin.register(Notificacao)
class NotificacaoAdmin(admin.ModelAdmin):
    list_display = ("titulo", "destinatario", "canal", "lida", "criado_em")
    list_filter = ("canal", "lida")
    readonly_fields = [campo.name for campo in Notificacao._meta.fields]
