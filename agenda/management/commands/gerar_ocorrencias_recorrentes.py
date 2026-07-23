from django.core.management.base import BaseCommand

from agenda.services import gerar_ocorrencias_recorrentes


class Command(BaseCommand):
    help = (
        "Gera as próximas ocorrências (ViagemProgramada) de cada série de "
        "viagem recorrente ativa, adicionando automaticamente os pacientes "
        "com recorrência naquela série. Pensado para rodar diariamente."
    )

    def handle(self, *args, **options):
        total = gerar_ocorrencias_recorrentes()
        self.stdout.write(self.style.SUCCESS(f"{total} ocorrencia(s) gerada(s)."))
