"""Escuta a mesma transição de status que já dispara notificação ao
paciente (`solicitacoes.signals.transicao_realizada`) e, quando o pedido
é aprovado, encaminha o registro ao e-SUS APS (Fase 10). Sem
`ESUS_API_URL` configurado, o envio vira no-op — ver
`integracao_esus/services/esus_api_client.py`."""
from django.dispatch import receiver


def conectar():
    """Chamado uma vez em `IntegracaoEsusConfig.ready()`."""
    from solicitacoes.models import SolicitacaoTFD
    from solicitacoes.signals import transicao_realizada

    from . import services

    @receiver(transicao_realizada, weak=False, dispatch_uid="integracao_esus_enviar_ao_aprovar")
    def _enviar_ao_aprovar(sender, solicitacao, status_anterior, status_novo, autor, **kwargs):
        if status_novo == SolicitacaoTFD.Status.APROVADO:
            services.enviar_solicitacao(solicitacao)
