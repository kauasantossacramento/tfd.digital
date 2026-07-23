"""Orquestração do envio de uma solicitação ao e-SUS APS (Fase 10) —
quem chama isso nunca precisa saber se o envio foi síncrono, assíncrono,
ou se a integração nem está configurada."""
import logging

from ..models import LogIntegracao
from ..serializers import montar_payload_ledi_aps
from . import esus_api_client

logger = logging.getLogger("integracao_esus")


def enviar_solicitacao(solicitacao):
    """Cria/atualiza o `LogIntegracao` da solicitação e enfileira o envio
    assíncrono (retry com backoff fica no `tasks.py`). Nunca bloqueia
    quem chama — nem em caso de erro."""
    from ..tasks import enviar_solicitacao_esus_task

    log, _ = LogIntegracao.objects.get_or_create(
        solicitacao=solicitacao, defaults={"status": LogIntegracao.Status.PENDENTE})
    enviar_solicitacao_esus_task.delay(log.pk)
    return log


def processar_envio(log_id):
    """Chamado pela tarefa Celery — faz UMA tentativa de envio e atualiza
    o `LogIntegracao` de acordo com o resultado."""
    log = LogIntegracao.objects.select_related("solicitacao__paciente").get(pk=log_id)
    log.tentativas += 1
    payload = montar_payload_ledi_aps(log.solicitacao)
    log.payload_enviado = payload

    try:
        resposta = esus_api_client.enviar_payload(payload)
    except esus_api_client.EsusNaoConfigurado as erro:
        # não é uma falha transitória — não adianta tentar de novo
        log.status = LogIntegracao.Status.ESGOTADO
        log.ultimo_erro = str(erro)
        log.save()
        return log
    except esus_api_client.EsusIndisponivel as erro:
        log.status = LogIntegracao.Status.FALHA
        log.ultimo_erro = str(erro)
        log.save()
        raise  # deixa o Celery decidir o backoff/reagendamento

    log.status = LogIntegracao.Status.SUCESSO
    log.resposta_recebida = str(resposta)
    log.save()
    return log
