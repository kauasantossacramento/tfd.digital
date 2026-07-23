"""Despacho assíncrono dos canais externos de uma notificação (Fase 6).

A `Notificacao` in-app já é gravada de forma síncrona em
`notificacoes/services.py::notificar()` — o que essa tarefa faz é só o
resto (push + e-mail), fora do ciclo de request/response, para que agendar
uma viagem ou decidir uma solicitação nunca fique esperando uma chamada de
rede para o Firebase ou para o servidor de e-mail responder.
"""
from celery import shared_task

from . import email, push


@shared_task
def enviar_notificacao_assincrona_task(notificacao_id):
    from .models import Notificacao

    try:
        notificacao = Notificacao.objects.select_related("destinatario").get(pk=notificacao_id)
    except Notificacao.DoesNotExist:
        return

    push.enviar_push_para_usuario(notificacao.destinatario, notificacao.titulo, notificacao.mensagem)
    email.enviar_email_para_usuario(notificacao.destinatario, notificacao.titulo, notificacao.mensagem)
