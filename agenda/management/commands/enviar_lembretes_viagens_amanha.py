from django.core.management.base import BaseCommand

from agenda.services import enviar_lembretes_viagens_amanha


class Command(BaseCommand):
    help = (
        "Envia o lembrete D-1: avisa todo passageiro com conta vinculada sobre "
        "a viagem de TFD do dia seguinte. Pensado para rodar diariamente (via "
        "Celery Beat em produção)."
    )

    def handle(self, *args, **options):
        total = enviar_lembretes_viagens_amanha()
        self.stdout.write(self.style.SUCCESS(f"{total} lembrete(s) de viagem enviado(s)."))
