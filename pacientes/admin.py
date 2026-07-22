from django.contrib import admin

from .models import Paciente


@admin.register(Paciente)
class PacienteAdmin(admin.ModelAdmin):
    list_display = ("nome_completo", "cpf", "cidade", "cadastro_completo", "atualizado_em")
    list_filter = ("cadastro_completo", "eh_pcd")
    search_fields = ("nome_completo", "cpf", "cartao_sus")
