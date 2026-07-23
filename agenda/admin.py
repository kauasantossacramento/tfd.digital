from django.contrib import admin

from .models import Motorista, PassageiroViagem, UnidadeReferencia, Veiculo, ViagemProgramada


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


class PassageiroInline(admin.TabularInline):
    model = PassageiroViagem
    extra = 0
    readonly_fields = ("nome_exibicao", "cpf_exibicao")
    fields = ("solicitacao", "paciente", "nome_manual", "cpf_manual", "telefone_manual")


@admin.register(ViagemProgramada)
class ViagemProgramadaAdmin(admin.ModelAdmin):
    list_display = ("data", "horario_saida", "veiculo", "motorista", "status", "vagas_ocupadas", "vagas_disponiveis")
    list_filter = ("status", "veiculo", "motorista")
    inlines = (PassageiroInline,)
