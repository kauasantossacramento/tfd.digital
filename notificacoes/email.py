"""Envio de notificações por e-mail (Fase 6).

Mesmo padrão de `push.py`: nunca levanta exceção (falha de e-mail não pode
derrubar uma transição de status ou o agendamento de uma viagem) e é um
no-op silencioso quando o usuário não tem e-mail cadastrado. O backend/host
SMTP em si já é configurado por ambiente em `config/settings/*.py`.
"""
import logging

from django.conf import settings
from django.core.mail import send_mail

logger = logging.getLogger("notificacoes.email")


def enviar_email_para_usuario(usuario, titulo, mensagem):
    if not usuario.email:
        return
    try:
        send_mail(
            subject=titulo,
            message=mensagem,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[usuario.email],
        )
    except Exception:
        logger.exception("Falha ao enviar e-mail para o usuário %s.", usuario.pk)
