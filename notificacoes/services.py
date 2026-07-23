"""NotificationService canal-agnóstico (regra 4.4).

Cria a notificação in-app na hora (rápido, é só uma escrita local) e
enfileira o resto (push + e-mail) numa tarefa Celery assíncrona
(`tasks.enviar_notificacao_assincrona_task`) — quem chama `notificar()`
nunca fica esperando uma chamada de rede para o Firebase ou para o
servidor de e-mail responderem. SMS/WhatsApp entram no mesmo lugar
(`tasks.py`) quando o município tiver um provedor definido."""
from .models import Notificacao


def notificar(destinatario, titulo, mensagem, solicitacao=None):
    notificacao = Notificacao.objects.create(
        destinatario=destinatario,
        titulo=titulo,
        mensagem=mensagem,
        solicitacao=solicitacao,
        canal=Notificacao.Canal.IN_APP,
    )
    from .tasks import enviar_notificacao_assincrona_task

    enviar_notificacao_assincrona_task.delay(notificacao.pk)
    return notificacao
