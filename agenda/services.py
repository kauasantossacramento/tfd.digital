"""Regras de negócio do agendamento de viagens (seção "Secretaria: veículos
e viagens"). Views nunca mexem direto nos models — sempre por aqui."""
import datetime

from django.utils import timezone

from .models import PassageiroViagem, SerieViagemRecorrente, ViagemProgramada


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


def _descricao_itinerario(viagem_programada):
    partes = [
        f"Sua viagem foi marcada para {viagem_programada.data:%d/%m/%Y} às "
        f"{viagem_programada.horario_saida:%H:%M}, saindo de {viagem_programada.local_embarque}.",
    ]
    paradas = viagem_programada.lista_paradas
    if paradas:
        partes.append("Paradas: " + ", ".join(paradas) + ".")
    if viagem_programada.previsao_retorno:
        partes.append(f"Previsão de retorno: {viagem_programada.previsao_retorno:%H:%M}.")
    return " ".join(partes)


def notificar_passageiros_viagem(viagem_programada, mensagem=None):
    """Avisa (in-app + push) todo passageiro com conta vinculada sobre o
    itinerário da viagem — "compartilhado com os cidadãos"."""
    from notificacoes.services import notificar

    mensagem = mensagem or _descricao_itinerario(viagem_programada)
    for passageiro in viagem_programada.passageiros.select_related("paciente__usuario"):
        if passageiro.paciente_id:
            notificar(
                destinatario=passageiro.paciente.usuario,
                titulo="Itinerário da sua viagem",
                mensagem=mensagem,
            )


def adicionar_passageiro_de_solicitacao(viagem_programada, solicitacao, autor):
    """Aloca uma solicitação APROVADA como passageiro — dispara a transição
    de status (services.agendar, já existente desde a Fase 3), que já
    notifica o paciente in-app/push com o itinerário."""
    from solicitacoes import services as solicitacoes_services

    _garantir_vaga(viagem_programada)
    if PassageiroViagem.objects.filter(solicitacao=solicitacao).exists():
        raise PassageiroJaAlocado("Esta solicitação já está associada a uma viagem.")

    passageiro = PassageiroViagem.objects.create(
        viagem_programada=viagem_programada, solicitacao=solicitacao,
        paciente=solicitacao.paciente,
    )
    solicitacoes_services.agendar(
        solicitacao, autor, descricao_viagem=_descricao_itinerario(viagem_programada))
    return passageiro


def adicionar_passageiro_manual(viagem_programada, nome, cpf, telefone=""):
    """Cadastra alguém que foi à Secretaria pedir uma vaga diretamente,
    sem (ainda) uma solicitação de TFD no sistema. Se já existir uma
    conta com esse CPF, vincula na hora; senão, fica pendente até a
    pessoa criar a conta (ver `vincular_passageiro_por_cpf`)."""
    from core.encrypted_fields import hash_cpf
    from pacientes.models import Paciente

    _garantir_vaga(viagem_programada)
    paciente_existente = Paciente.objects.filter(cpf_hash=hash_cpf(cpf)).first() if cpf else None

    ja_na_viagem = viagem_programada.passageiros.filter(cpf_manual=cpf) if cpf else PassageiroViagem.objects.none()
    if paciente_existente:
        ja_na_viagem = ja_na_viagem | viagem_programada.passageiros.filter(paciente=paciente_existente)
    if cpf and ja_na_viagem.exists():
        raise PassageiroJaAlocado("Este CPF já está na lista de passageiros desta viagem.")

    passageiro = PassageiroViagem.objects.create(
        viagem_programada=viagem_programada,
        paciente=paciente_existente,
        nome_manual=nome,
        cpf_manual=cpf,
        telefone_manual=telefone,
    )
    if paciente_existente:
        from notificacoes.services import notificar
        notificar(
            destinatario=paciente_existente.usuario,
            titulo="Você foi incluído(a) numa viagem de TFD",
            mensagem=_descricao_itinerario(viagem_programada),
        )
    return passageiro


def editar_viagem(viagem_programada, dados, notificar=True):
    """Edita uma ocorrência já existente. Se ela pertence a uma série,
    marca `personalizada=True` — protege essa data de ser sobrescrita
    numa propagação futura da série (seção "não engessado")."""
    campos = (
        "veiculo", "motorista", "horario_saida", "local_embarque",
        "itinerario", "paradas", "previsao_retorno",
    )
    for campo in campos:
        if campo in dados:
            setattr(viagem_programada, campo, dados[campo])
    if viagem_programada.serie_id:
        viagem_programada.personalizada = True
    viagem_programada.save()
    if notificar and viagem_programada.passageiros.exists():
        notificar_passageiros_viagem(
            viagem_programada,
            "Os detalhes da sua viagem foram atualizados. " + _descricao_itinerario(viagem_programada),
        )
    return viagem_programada


def aplicar_serie_as_futuras(serie):
    """"Propagar e afetar as outras": aplica os valores atuais da série a
    todas as ocorrências futuras já geradas que NÃO foram personalizadas
    individualmente. Retorna quantas ocorrências foram atualizadas."""
    ocorrencias = serie.ocorrencias.filter(
        data__gte=timezone.localdate(),
        status=ViagemProgramada.Status.AGENDADA,
        personalizada=False,
    )
    total = ocorrencias.update(
        veiculo=serie.veiculo,
        motorista=serie.motorista,
        horario_saida=serie.horario_saida,
        local_embarque=serie.local_embarque,
        itinerario=serie.itinerario,
        previsao_retorno=serie.previsao_retorno,
    )
    for ocorrencia in ocorrencias:
        notificar_passageiros_viagem(ocorrencia)
    return total


def gerar_ocorrencias_recorrentes(semanas_a_frente=8):
    """Garante que cada série ativa tenha uma `ViagemProgramada` gerada
    para cada data correspondente ao seu dia da semana, dentro da janela
    de `semanas_a_frente`. Idempotente — nunca duplica uma ocorrência já
    existente para a mesma data. Ao criar uma ocorrência nova, adiciona
    automaticamente os pacientes com recorrência ativa naquela série."""
    hoje = timezone.localdate()
    limite = hoje + datetime.timedelta(weeks=semanas_a_frente)
    total_criadas = 0

    for serie in SerieViagemRecorrente.objects.filter(ativo=True):
        data_fim_serie = min(serie.data_fim, limite) if serie.data_fim else limite
        data = max(serie.data_inicio, hoje)
        # avança até a primeira ocorrência do dia da semana certo
        deslocamento = (serie.dia_semana - data.weekday()) % 7
        data += datetime.timedelta(days=deslocamento)

        while data <= data_fim_serie:
            existe = ViagemProgramada.objects.filter(serie=serie, data=data).exists()
            if not existe:
                ocorrencia = ViagemProgramada.objects.create(
                    veiculo=serie.veiculo, motorista=serie.motorista, data=data,
                    horario_saida=serie.horario_saida, local_embarque=serie.local_embarque,
                    itinerario=serie.itinerario, previsao_retorno=serie.previsao_retorno,
                    serie=serie, criado_por=serie.criado_por,
                )
                total_criadas += 1
                for recorrencia in serie.pacientes_recorrentes.filter(ativo=True).select_related("paciente"):
                    if ocorrencia.lotada:
                        break
                    adicionar_passageiro_manual(
                        ocorrencia, recorrencia.paciente.nome_completo,
                        recorrencia.paciente.cpf, recorrencia.paciente.telefone_contato,
                    )
            data += datetime.timedelta(days=7)

    return total_criadas


def enviar_lembretes_viagens_amanha():
    """Lembrete D-1 (Fase 6): na véspera, avisa todo passageiro com conta
    vinculada sobre a viagem do dia seguinte. Idempotente via
    `lembrete_enviado` — seguro rodar mais de uma vez no mesmo dia (mesmo
    padrão de `gerar_ocorrencias_recorrentes`)."""
    amanha = timezone.localdate() + datetime.timedelta(days=1)
    total = 0
    viagens = ViagemProgramada.objects.filter(
        data=amanha, status=ViagemProgramada.Status.AGENDADA, lembrete_enviado=False,
    )
    for viagem in viagens:
        notificar_passageiros_viagem(
            viagem, "Lembrete: sua viagem de TFD é amanhã. " + _descricao_itinerario(viagem))
        viagem.lembrete_enviado = True
        viagem.save(update_fields=["lembrete_enviado"])
        total += 1
    return total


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
