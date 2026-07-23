"""Recriptografa o CPF de usuários já existentes e preenche cpf_hash
(Fase 9). Segura de rodar mais de uma vez: valores já cifrados são lidos
de volta (decrypt) e regravados sem mudar o CPF original."""
from django.db import migrations

from core.encrypted_fields import hash_cpf


def preencher_cpf_hash(apps, schema_editor):
    Usuario = apps.get_model("accounts", "Usuario")
    for usuario in Usuario.objects.exclude(cpf=None).exclude(cpf=""):
        usuario.cpf_hash = hash_cpf(usuario.cpf)
        usuario.save(update_fields=["cpf", "cpf_hash"])


def reverter(apps, schema_editor):
    Usuario = apps.get_model("accounts", "Usuario")
    Usuario.objects.update(cpf_hash=None)


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0002_usuario_cpf_hash_alter_usuario_cpf"),
    ]

    operations = [
        migrations.RunPython(preencher_cpf_hash, reverter),
    ]
