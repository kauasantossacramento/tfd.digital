"""Tarefa Celery do envio ao e-SUS APS (Fase 10) — retry automático com
backoff exponencial em caso de indisponibilidade de rede, sem perder a
solicitação (o `LogIntegracao` já existe antes da primeira tentativa).

Não usa `autoretry_for` puro porque, ao esgotar as tentativas, ele
re-levanta a exceção original e o `LogIntegracao` ficaria parado em
FALHA para sempre — controlamos o retry manualmente para poder marcar
ESGOTADO no fim (ver `models.LogIntegracao.Status`)."""
from celery import shared_task

from .models import LogIntegracao
from .services import esus_api_client, processar_envio

MAX_TENTATIVAS = 5


@shared_task(bind=True, max_retries=MAX_TENTATIVAS)
def enviar_solicitacao_esus_task(self, log_id):
    try:
        return processar_envio(log_id)
    except esus_api_client.EsusIndisponivel as erro:
        if self.request.retries >= MAX_TENTATIVAS:
            LogIntegracao.objects.filter(pk=log_id).update(
                status=LogIntegracao.Status.ESGOTADO, ultimo_erro=str(erro))
            return None
        # backoff exponencial com jitter: 2^tentativa minutos, até 10 min
        atraso = min(60 * (2 ** self.request.retries), 600)
        raise self.retry(exc=erro, countdown=atraso)
