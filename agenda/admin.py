from django.contrib import admin

from .models import (
    Itinerario,
    Motorista,
    PassageiroViagem,
    RecorrenciaTransporte,
    SerieViagemRecorrente,
    UnidadeReferencia,
    Veiculo,
    ViagemProgramada,
)


@admin.register(UnidadeReferencia)
class UnidadeReferenciaAdmin(admin.ModelAdmin):
    list_display = ("nome", "cidade", "telefone")
    search_fields = ("nome", "cidade")


@admin.register(Motorista)
class MotoristaAdmin(admin.ModelAdmin):
    list_display = ("nome", "telefone", "cnh", "ativo")
    list_filter = ("ativo",)
    search_fields = ("nome",)


@admin.register(Veiculo)
class VeiculoAdmin(admin.ModelAdmin):
    list_display = ("placa", "modelo", "capacidade", "ativo")
    list_filter = ("ativo",)
    search_fields = ("placa", "modelo")


@admin.register(Itinerario)
class ItinerarioAdmin(admin.ModelAdmin):
    list_display = ("nome", "ponto_partida_padrao", "ativo")
    list_filter = ("ativo",)
    search_fields = ("nome",)


class RecorrenciaInline(admin.TabularInline):
    model = RecorrenciaTransporte
    extra = 0
    fields = ("paciente", "ativo")


@admin.register(SerieViagemRecorrente)
class SerieViagemRecorrenteAdmin(admin.ModelAdmin):
    list_display = ("nome", "dia_semana", "veiculo", "motorista", "data_inicio", "data_fim", "ativo")
    list_filter = ("ativo", "dia_semana", "veiculo")
    inlines = (RecorrenciaInline,)


class PassageiroInline(admin.TabularInline):
    model = PassageiroViagem
    extra = 0
    readonly_fields = ("nome_exibicao", "cpf_exibicao")
    fields = ("solicitacao", "paciente", "nome_manual", "cpf_manual", "telefone_manual")


@admin.register(ViagemProgramada)
class ViagemProgramadaAdmin(admin.ModelAdmin):
    list_display = ("data", "horario_saida", "veiculo", "motorista", "status", "serie", "vagas_ocupadas", "vagas_disponiveis")
    list_filter = ("status", "veiculo", "motorista", "serie")
    inlines = (PassageiroInline,)
