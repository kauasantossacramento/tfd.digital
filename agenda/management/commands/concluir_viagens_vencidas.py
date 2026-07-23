from django.core.management.base import BaseCommand

from agenda.services import concluir_viagens_vencidas


class Command(BaseCommand):
    help = (
        "Marca como 'Realizada' toda viagem programada cuja data já passou, "
        "e conclui as solicitações de TFD vinculadas que estavam 'Agendado'. "
        "Pensado para rodar diariamente (via Celery Beat em produção)."
    )

    def handle(self, *args, **options):
        total = concluir_viagens_vencidas()
        self.stdout.write(self.style.SUCCESS(f"{total} viagem(ns) concluída(s)."))
