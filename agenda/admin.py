from django.contrib import admin

from .models import UnidadeReferencia, Viagem


@admin.register(UnidadeReferencia)
class UnidadeReferenciaAdmin(admin.ModelAdmin):
    list_display = ("nome", "cidade", "telefone")
    search_fields = ("nome", "cidade")


@admin.register(Viagem)
class ViagemAdmin(admin.ModelAdmin):
    list_display = ("solicitacao", "data_viagem", "horario_saida", "status_viagem")
    list_filter = ("status_viagem",)
