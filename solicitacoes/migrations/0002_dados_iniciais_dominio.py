"""Carga inicial das tabelas de domínio (editáveis pela secretaria no admin)."""
from django.db import migrations

ESPECIALIDADES = [
    "Cardiologia", "Oncologia", "Neurologia", "Ortopedia", "Oftalmologia",
    "Nefrologia (Hemodiálise)", "Urologia", "Ginecologia", "Pediatria",
    "Psiquiatria", "Endocrinologia", "Reumatologia", "Hematologia",
    "Cirurgia Geral", "Otorrinolaringologia",
]

TIPOS_TRATAMENTO = [
    "Consulta especializada",
    "Exame",
    "Cirurgia",
    "Tratamento continuado (quimioterapia, hemodiálise...)",
    "Retorno / acompanhamento",
]


def carregar(apps, schema_editor):
    Especialidade = apps.get_model("solicitacoes", "Especialidade")
    TipoTratamento = apps.get_model("solicitacoes", "TipoTratamento")
    for nome in ESPECIALIDADES:
        Especialidade.objects.get_or_create(nome=nome)
    for nome in TIPOS_TRATAMENTO:
        TipoTratamento.objects.get_or_create(nome=nome)


def reverter(apps, schema_editor):
    apps.get_model("solicitacoes", "Especialidade").objects.filter(
        nome__in=ESPECIALIDADES).delete()
    apps.get_model("solicitacoes", "TipoTratamento").objects.filter(
        nome__in=TIPOS_TRATAMENTO).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("solicitacoes", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(carregar, reverter),
    ]
