from django.contrib import admin

from .models import UnidadeReferencia, Veiculo, Viagem


@admin.register(UnidadeReferencia)
class UnidadeReferenciaAdmin(admin.ModelAdmin):
    list_display = ("nome", "cidade", "telefone")
    search_fields = ("nome", "cidade")


@admin.register(Veiculo)
class VeiculoAdmin(admin.ModelAdmin):
    list_display = ("placa", "modelo", "capacidade", "motorista_padrao", "ativo")
    list_filter = ("ativo",)
    search_fields = ("placa", "modelo")


@admin.register(Viagem)
class ViagemAdmin(admin.ModelAdmin):
    list_display = ("solicitacao", "data_viagem", "horario_saida", "veiculo", "status_viagem")
    list_filter = ("status_viagem", "veiculo")
