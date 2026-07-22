from django.contrib import admin

from .models import (
    DocumentoAnexo,
    Especialidade,
    HistoricoSolicitacao,
    LaudoMedico,
    SolicitacaoTFD,
    TipoTratamento,
)


@admin.register(Especialidade)
class EspecialidadeAdmin(admin.ModelAdmin):
    list_display = ("nome", "ativo")
    list_filter = ("ativo",)


@admin.register(TipoTratamento)
class TipoTratamentoAdmin(admin.ModelAdmin):
    list_display = ("nome", "ativo")
    list_filter = ("ativo",)


class LaudoInline(admin.StackedInline):
    model = LaudoMedico
    extra = 0


class DocumentoInline(admin.TabularInline):
    model = DocumentoAnexo
    extra = 0


class HistoricoInline(admin.TabularInline):
    model = HistoricoSolicitacao
    extra = 0
    readonly_fields = ("status_anterior", "status_novo", "autor", "descricao", "criado_em")
    can_delete = False


@admin.register(SolicitacaoTFD)
class SolicitacaoTFDAdmin(admin.ModelAdmin):
    list_display = ("protocolo", "paciente", "especialidade", "status", "data_criacao")
    list_filter = ("status", "especialidade")
    search_fields = ("protocolo", "paciente__nome_completo", "paciente__cpf")
    readonly_fields = ("protocolo", "status", "data_criacao", "data_ultima_atualizacao")
    inlines = (LaudoInline, DocumentoInline, HistoricoInline)
