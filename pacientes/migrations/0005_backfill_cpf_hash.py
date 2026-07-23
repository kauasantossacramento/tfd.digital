"""Recriptografa CPF/CNS/RG de pacientes e acompanhantes já existentes e
preenche Paciente.cpf_hash (Fase 9). Segura de rodar mais de uma vez."""
from django.db import migrations

from core.encrypted_fields import hash_cpf


def recriptografar(apps, schema_editor):
    Paciente = apps.get_model("pacientes", "Paciente")
    for paciente in Paciente.objects.all():
        paciente.cpf_hash = hash_cpf(paciente.cpf) if paciente.cpf else None
        paciente.save(update_fields=["cpf", "cpf_hash", "cartao_sus", "rg"])

    Acompanhante = apps.get_model("pacientes", "Acompanhante")
    for acompanhante in Acompanhante.objects.all():
        acompanhante.save(update_fields=["cpf", "rg"])


def reverter(apps, schema_editor):
    Paciente = apps.get_model("pacientes", "Paciente")
    Paciente.objects.update(cpf_hash=None)


class Migration(migrations.Migration):

    dependencies = [
        ("pacientes", "0004_paciente_cpf_hash_alter_acompanhante_cpf_and_more"),
    ]

    operations = [
        migrations.RunPython(recriptografar, reverter),
    ]
