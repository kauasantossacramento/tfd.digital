"""Regras de negócio do agendamento de viagens (seção "Secretaria: veículos
e viagens"). Views nunca mexem direto nos models — sempre por aqui."""
from django.utils import timezone

from .models import PassageiroViagem, ViagemProgramada


class SemVagaDisponivel(Exception):
    """A viagem já está com todos os assentos ocupados."""


class PassageiroJaAlocado(Exception):
    """Essa solicitação ou CPF já tem um assento numa viagem."""


def vincular_passageiro_por_cpf(cpf, paciente):
    """Ao surgir um `Paciente` novo (conta criada ou cadastro concluído)
    com esse CPF, associa retroativamente qualquer assento manual que a
    Secretaria já tinha reservado para esse CPF, mas ainda sem conta."""
    if not cpf:
        return 0
    return PassageiroViagem.objects.filter(
        cpf_manual=cpf, paciente__isnull=True, solicitacao__isnull=True,
    ).update(paciente=paciente)


def _garantir_vaga(viagem_programada):
    if viagem_programada.lotada:
        raise SemVagaDisponivel(
            f"O veículo {viagem_programada.veiculo.placa} já está lotado nesta viagem."
        )


def adicionar_passageiro_de_solicitacao(viagem_programada, solicitacao, autor):
    """Aloca uma solicitação APROVADA como passageiro — dispara a transição
    de status (services.agendar, já existente desde a Fase 3), que já
    notifica o paciente in-app/push."""
    from solicitacoes import services as solicitacoes_services

    _garantir_vaga(viagem_programada)
    if PassageiroViagem.objects.filter(solicitacao=solicitacao).exists():
        raise PassageiroJaAlocado("Esta solicitação já está associada a uma viagem.")

    passageiro = PassageiroViagem.objects.create(
        viagem_programada=viagem_programada, solicitacao=solicitacao,
        paciente=solicitacao.paciente,
    )
    descricao = (
        f"Sua viagem foi marcada para {viagem_programada.data:%d/%m/%Y} às "
        f"{viagem_programada.horario_saida:%H:%M}, saindo de {viagem_programada.local_embarque}."
    )
    solicitacoes_services.agendar(solicitacao, autor, descricao_viagem=descricao)
    return passageiro


def adicionar_passageiro_manual(viagem_programada, nome, cpf, telefone=""):
    """Cadastra alguém que foi à Secretaria pedir uma vaga diretamente,
    sem (ainda) uma solicitação de TFD no sistema. Se já existir uma
    conta com esse CPF, vincula na hora; senão, fica pendente até a
    pessoa criar a conta (ver `vincular_passageiro_por_cpf`)."""
    from pacientes.models import Paciente

    _garantir_vaga(viagem_programada)
    paciente_existente = Paciente.objects.filter(cpf=cpf).first() if cpf else None

    ja_na_viagem = viagem_programada.passageiros.filter(cpf_manual=cpf) if cpf else PassageiroViagem.objects.none()
    if paciente_existente:
        ja_na_viagem = ja_na_viagem | viagem_programada.passageiros.filter(paciente=paciente_existente)
    if cpf and ja_na_viagem.exists():
        raise PassageiroJaAlocado("Este CPF já está na lista de passageiros desta viagem.")

    return PassageiroViagem.objects.create(
        viagem_programada=viagem_programada,
        paciente=paciente_existente,
        nome_manual=nome,
        cpf_manual=cpf,
        telefone_manual=telefone,
    )


def concluir_viagens_vencidas():
    """Toda viagem programada cuja data já passou vira "Realizada", e as
    solicitações vinculadas que estavam "Agendado" são concluídas —
    chamado diariamente (comando de management ou tarefa Celery Beat)."""
    from solicitacoes import services as solicitacoes_services
    from solicitacoes.models import SolicitacaoTFD

    viagens = ViagemProgramada.objects.filter(
        status=ViagemProgramada.Status.AGENDADA, data__lt=timezone.localdate(),
    )
    total = 0
    for viagem in viagens:
        viagem.status = ViagemProgramada.Status.REALIZADA
        viagem.save(update_fields=["status"])
        for passageiro in viagem.passageiros.select_related("solicitacao"):
            solicitacao = passageiro.solicitacao
            if solicitacao and solicitacao.status == SolicitacaoTFD.Status.AGENDADO:
                solicitacoes_services.concluir(solicitacao)
        total += 1
    return total
