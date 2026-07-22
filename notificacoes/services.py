"""NotificationService canal-agnóstico (regra 4.4).

Cria a notificação in-app e, se o usuário tiver dispositivo(s) registrado(s)
e o Firebase estiver configurado, também dispara push (ver `push.py`). O
envio por e-mail/SMS/WhatsApp assíncrono via Celery chega na Fase 6, sem
precisar mudar quem chama `notificar()`.
"""
from . import push
from .models import Notificacao


def notificar(destinatario, titulo, mensagem, solicitacao=None):
    notificacao = Notificacao.objects.create(
        destinatario=destinatario,
        titulo=titulo,
        mensagem=mensagem,
        solicitacao=solicitacao,
        canal=Notificacao.Canal.IN_APP,
    )
    push.enviar_push_para_usuario(destinatario, titulo, mensagem)
    return notificacao
