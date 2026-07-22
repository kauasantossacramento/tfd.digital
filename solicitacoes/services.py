"""Máquina de estados da SolicitacaoTFD (seção 2.3 do manual).

Único caminho legítimo para mudar `status`. Cada transição validada:
1. grava `HistoricoSolicitacao` (timeline em linguagem simples);
2. emite o signal `transicao_realizada` (o app notificacoes escuta e cria a
   Notificacao ao paciente — regra 4.4).
"""
from django.db import transaction

from .models import HistoricoSolicitacao, SolicitacaoTFD
from .signals import transicao_realizada

Status = SolicitacaoTFD.Status


class TransicaoInvalida(Exception):
    """Transição de status não permitida pela máquina de estados."""


TRANSICOES_VALIDAS = {
    Status.RASCUNHO: {Status.AGUARDANDO_ANALISE, Status.CANCELADO},
    Status.AGUARDANDO_ANALISE: {Status.EM_ANALISE, Status.NEGADO, Status.CANCELADO},
    Status.EM_ANALISE: {
        Status.APROVADO, Status.DOCUMENTACAO_PENDENTE, Status.NEGADO, Status.CANCELADO,
    },
    Status.DOCUMENTACAO_PENDENTE: {Status.EM_ANALISE, Status.NEGADO, Status.CANCELADO},
    Status.APROVADO: {Status.AGENDADO, Status.NEGADO, Status.CANCELADO},
    Status.AGENDADO: {Status.CONCLUIDO, Status.APROVADO, Status.CANCELADO},
    Status.CONCLUIDO: set(),
    Status.NEGADO: set(),
    Status.CANCELADO: set(),
}


def _transicionar(solicitacao, novo_status, autor=None, descricao="", **campos):
    atual = solicitacao.status
    if novo_status not in TRANSICOES_VALIDAS.get(atual, set()):
        raise TransicaoInvalida(
            f"Transição inválida: {atual} → {novo_status} ({solicitacao})."
        )
    with transaction.atomic():
        anterior = solicitacao.status
        solicitacao.status = novo_status
        for campo, valor in campos.items():
            setattr(solicitacao, campo, valor)
        solicitacao.save()
        HistoricoSolicitacao.objects.create(
            solicitacao=solicitacao,
            status_anterior=anterior,
            status_novo=novo_status,
            autor=autor,
            descricao=descricao or solicitacao.status_amigavel,
        )
    transicao_realizada.send(
        sender=SolicitacaoTFD, solicitacao=solicitacao,
        status_anterior=anterior, status_novo=novo_status, autor=autor,
    )
    return solicitacao


# ---------------------------------------------------------------------------
# Ações de negócio nomeadas (usar sempre estas, nunca _transicionar direto)
# ---------------------------------------------------------------------------

def enviar(solicitacao, autor=None):
    """Paciente envia o pedido → entra na fila da secretaria."""
    return _transicionar(
        solicitacao, Status.AGUARDANDO_ANALISE, autor=autor,
        descricao=(
            f"Pedido enviado com sucesso! Seu número de protocolo é "
            f"{solicitacao.protocolo}. Agora é com a Secretaria: seu pedido "
            "entrou na fila de análise."
        ),
    )


def iniciar_analise(solicitacao, autor):
    return _transicionar(
        solicitacao, Status.EM_ANALISE, autor=autor,
        descricao="Seu pedido começou a ser avaliado pela equipe da Secretaria.",
        responsavel_analise=autor,
    )


def aprovar(solicitacao, autor):
    return _transicionar(
        solicitacao, Status.APROVADO, autor=autor,
        descricao=(
            "Boa notícia: seu pedido foi APROVADO! O próximo passo é a "
            "Secretaria agendar sua viagem. Você será avisado da data."
        ),
    )


def solicitar_documentacao(solicitacao, autor, pendencia_descricao):
    if not pendencia_descricao:
        raise ValueError("Descreva qual documentação está pendente.")
    return _transicionar(
        solicitacao, Status.DOCUMENTACAO_PENDENTE, autor=autor,
        descricao=f"Falta um documento para continuar: {pendencia_descricao}",
        pendencia_descricao=pendencia_descricao,
    )


def reenviar_documentacao(solicitacao, autor=None):
    """Paciente reenviou o que faltava → volta para análise."""
    return _transicionar(
        solicitacao, Status.EM_ANALISE, autor=autor,
        descricao="Documento recebido! Seu pedido voltou para análise.",
        pendencia_descricao="",
    )


def negar(solicitacao, autor, motivo_negativa):
    if not motivo_negativa:
        raise ValueError("O motivo da negativa é obrigatório.")
    return _transicionar(
        solicitacao, Status.NEGADO, autor=autor,
        descricao=(
            "Seu pedido não pôde ser aprovado. Motivo: "
            f"{motivo_negativa} Em caso de dúvida, fale com a Secretaria."
        ),
        motivo_negativa=motivo_negativa,
    )


def agendar(solicitacao, autor, descricao_viagem=""):
    return _transicionar(
        solicitacao, Status.AGENDADO, autor=autor,
        descricao=descricao_viagem or "Sua viagem foi marcada! Veja a data, o horário e o local de saída.",
    )


def concluir(solicitacao, autor=None):
    return _transicionar(
        solicitacao, Status.CONCLUIDO, autor=autor,
        descricao="Atendimento concluído. Cuide-se! Se precisar de novo TFD, faça um novo pedido.",
    )


def cancelar(solicitacao, autor=None, motivo=""):
    return _transicionar(
        solicitacao, Status.CANCELADO, autor=autor,
        descricao="Este pedido foi cancelado." + (f" Motivo: {motivo}" if motivo else ""),
    )
