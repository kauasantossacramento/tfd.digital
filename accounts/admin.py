from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import Usuario


@admin.register(Usuario)
class UsuarioAdmin(UserAdmin):
    list_display = ("username", "get_full_name", "cpf", "tipo_perfil", "is_active")
    list_filter = ("tipo_perfil", "is_active")
    fieldsets = UserAdmin.fieldsets + (
        ("TFD Digital", {"fields": ("cpf", "telefone", "tipo_perfil", "primeiro_acesso", "aceite_termos_lgpd_em")}),
    )
