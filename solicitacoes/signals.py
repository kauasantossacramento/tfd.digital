"""Signal de transição de status (regra 4.4 do manual).

`services._transicionar` emite `transicao_realizada`; o receiver abaixo cria
a Notificacao in-app ao paciente. Envio por e-mail/SMS/WhatsApp entra na
Fase 6 via NotificationService + Celery, escutando este mesmo signal.
"""
import django.dispatch
from django.dispatch import receiver

transicao_realizada = django.dispatch.Signal()


@receiver(transicao_realizada)
def notificar_paciente(sender, solicitacao, status_anterior, status_novo, autor, **kwargs):
    from notificacoes.services import notificar

    ultimo_evento = solicitacao.historico.order_by("-criado_em").first()
    notificar(
        destinatario=solicitacao.paciente.usuario,
        titulo=f"Atualização do pedido {solicitacao.protocolo}",
        mensagem=ultimo_evento.descricao if ultimo_evento else solicitacao.status_amigavel,
        solicitacao=solicitacao,
    )
