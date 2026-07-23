"""Tarefa Celery Beat: conclusão automática de viagens vencidas.

Requer um processo `celery beat` rodando (ver docker-compose.yml e
CELERY_BEAT_SCHEDULE em config/settings/base.py) — em desenvolvimento sem
Docker, use o comando de management equivalente para testar manualmente:
`python manage.py concluir_viagens_vencidas`.
"""
from celery import shared_task

from .services import (
    concluir_viagens_vencidas,
    enviar_lembretes_viagens_amanha,
    gerar_ocorrencias_recorrentes,
)


@shared_task
def concluir_viagens_vencidas_task():
    return concluir_viagens_vencidas()


@shared_task
def gerar_ocorrencias_recorrentes_task():
    return gerar_ocorrencias_recorrentes()


@shared_task
def enviar_lembretes_viagens_amanha_task():
    return enviar_lembretes_viagens_amanha()
