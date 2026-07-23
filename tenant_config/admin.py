from django.contrib import admin

from .models import ConfiguracaoInstitucional


@admin.register(ConfiguracaoInstitucional)
class ConfiguracaoInstitucionalAdmin(admin.ModelAdmin):
    readonly_fields = ("nome_programa",)
    fieldsets = (
        ("Identidade", {"fields": ("nome_programa", "nome_municipio", "logo", "logo_sistema", "brasao", "banner_capa")}),
        ("Cores", {"fields": ("cor_primaria", "cor_secundaria")}),
        ("Contato", {"fields": ("telefone_secretaria", "endereco_secretaria")}),
        ("Capa da home", {"fields": ("titulo_capa", "texto_ajuda_home")}),
        ("Regras e recursos", {"fields": ("distancia_minima_km", "habilitar_assistente_voz", "modo_assistente_voz")}),
    )

    def has_add_permission(self, request):
        # singleton: só permite criar se ainda não existe
        return not ConfiguracaoInstitucional.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False
