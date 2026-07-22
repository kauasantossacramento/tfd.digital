from django.contrib import admin

from .models import ConsentimentoLGPD, LogAcesso


@admin.register(LogAcesso)
class LogAcessoAdmin(admin.ModelAdmin):
    list_display = ("usuario", "recurso", "solicitacao", "criado_em")
    list_filter = ("recurso",)
    readonly_fields = [campo.name for campo in LogAcesso._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(ConsentimentoLGPD)
class ConsentimentoLGPDAdmin(admin.ModelAdmin):
    list_display = ("usuario", "versao_termo", "aceito_em")
    readonly_fields = [campo.name for campo in ConsentimentoLGPD._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
