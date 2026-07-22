"""Envio de notificações push via Firebase Cloud Messaging (FCM).

Só faz alguma coisa quando `settings.FIREBASE_CREDENTIALS_PATH` aponta para
um arquivo de credenciais de conta de serviço válido (ver seção "Firebase"
do `.env.example`). Sem isso configurado, `enviar_push_para_usuario` é um
no-op silencioso — o mesmo padrão já usado para GEMINI_API_KEY e para o
token do e-SUS neste projeto (recurso desligado por padrão, ligado só
quando o município configurar as chaves).

Import do `firebase_admin` é feito tardiamente (dentro da função), para
que a ausência ou erro de configuração nunca impeça o resto do sistema de
funcionar — o envio de push nunca pode derrubar uma transição de status.
"""
from django.conf import settings

_app_firebase = None


def _obter_app():
    """Inicializa o app do firebase-admin uma única vez (lazy singleton)."""
    global _app_firebase
    if _app_firebase is not None:
        return _app_firebase
    if not settings.FIREBASE_CREDENTIALS_PATH:
        return None

    import firebase_admin
    from firebase_admin import credentials

    credencial = credentials.Certificate(settings.FIREBASE_CREDENTIALS_PATH)
    _app_firebase = firebase_admin.initialize_app(credencial)
    return _app_firebase


def enviar_push_para_usuario(usuario, titulo, mensagem):
    """Envia push a todos os dispositivos do usuário. Nunca levanta exceção
    — falhas de push são registradas via `logging`, nunca quebram o fluxo
    principal (aprovação, negativa, agendamento etc.)."""
    if not settings.FIREBASE_CREDENTIALS_PATH:
        return

    dispositivos = usuario.dispositivos_push.all()
    if not dispositivos:
        return

    import logging

    from firebase_admin import messaging

    logger = logging.getLogger("notificacoes.push")

    try:
        _obter_app()
    except Exception:
        logger.exception("Falha ao inicializar o Firebase — push não enviado.")
        return

    for dispositivo in dispositivos:
        try:
            messaging.send(messaging.Message(
                notification=messaging.Notification(title=titulo, body=mensagem),
                token=dispositivo.token,
            ))
        except messaging.UnregisteredError:
            dispositivo.delete()  # token expirado/inválido: para de tentar
        except Exception:
            logger.exception("Falha ao enviar push para dispositivo %s.", dispositivo.pk)
