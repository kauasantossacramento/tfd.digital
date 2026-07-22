from django.contrib import admin

from .models import UnidadeReferencia


@admin.register(UnidadeReferencia)
class UnidadeReferenciaAdmin(admin.ModelAdmin):
    list_display = ("nome", "cidade", "telefone")
    search_fields = ("nome", "cidade")
