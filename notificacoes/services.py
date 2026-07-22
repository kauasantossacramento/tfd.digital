"""NotificationService canal-agnóstico (regra 4.4).

Na Fase 3 cria apenas a notificação in-app. Na Fase 6, esta mesma função
enfileira tarefas Celery de e-mail/SMS/WhatsApp conforme configuração,
sem mudar quem chama.
"""
from .models import Notificacao


def notificar(destinatario, titulo, mensagem, solicitacao=None):
    return Notificacao.objects.create(
        destinatario=destinatario,
        titulo=titulo,
        mensagem=mensagem,
        solicitacao=solicitacao,
        canal=Notificacao.Canal.IN_APP,
    )
