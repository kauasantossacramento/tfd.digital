"""Rotina de exportação e anonimização de dados de um paciente (Fase 9,
seção 2.4 — LGPD). Duas ações distintas:

- `exportar_dados_paciente`: monta um retrato completo dos dados pessoais
  do paciente (direito de acesso/portabilidade, LGPD art. 18) — self-service,
  o próprio cidadão pode baixar seus dados a qualquer momento.
- `anonimizar_paciente`: apaga/embaralha os campos que identificam a
  pessoa, mas preserva o histórico de solicitações/viagens em si (para
  estatística de gestão e obrigações de guarda de registro em saúde) —
  ação operacional, executada a pedido, nunca self-service (por isso só
  existe via comando de management, nunca por uma tela do paciente).
"""
import uuid

from django.utils import timezone


def exportar_dados_paciente(paciente):
    """Retorna um dicionário serializável em JSON com todos os dados
    pessoais do paciente — cadastro, solicitações, histórico e viagens."""
    usuario = paciente.usuario
    dados = {
        "conta": {
            "username": usuario.username,
            "nome": usuario.get_full_name(),
            "email": usuario.email,
            "telefone": usuario.telefone,
            "cpf": usuario.cpf,
            "data_cadastro": usuario.date_joined.isoformat(),
            "aceite_termos_lgpd_em": (
                usuario.aceite_termos_lgpd_em.isoformat() if usuario.aceite_termos_lgpd_em else None),
        },
        "cadastro_paciente": {
            "nome_completo": paciente.nome_completo,
            "data_nascimento": paciente.data_nascimento.isoformat() if paciente.data_nascimento else None,
            "cpf": paciente.cpf,
            "cartao_sus": paciente.cartao_sus,
            "rg": paciente.rg,
            "nome_mae": paciente.nome_mae,
            "endereco": {
                "cep": paciente.cep, "logradouro": paciente.logradouro, "numero": paciente.numero,
                "bairro": paciente.bairro, "cidade": paciente.cidade, "uf": paciente.uf,
            },
            "telefone_contato": paciente.telefone_contato,
            "telefone_alternativo": paciente.telefone_alternativo,
        },
        "solicitacoes": [],
    }

    for solicitacao in paciente.solicitacoes.all():
        item = {
            "protocolo": solicitacao.protocolo,
            "status": solicitacao.status_amigavel,
            "especialidade": str(solicitacao.especialidade) if solicitacao.especialidade_id else None,
            "cidade_destino": solicitacao.cidade_destino,
            "data_criacao": solicitacao.data_criacao.isoformat(),
            "historico": [
                {"data": e.criado_em.isoformat(), "descricao": e.descricao}
                for e in solicitacao.historico.all()
            ],
        }
        passageiro = getattr(solicitacao, "passageiro_viagem", None)
        if passageiro is not None:
            viagem = passageiro.viagem_programada
            item["viagem"] = {
                "data": viagem.data.isoformat(), "horario_saida": viagem.horario_saida.isoformat(),
                "local_embarque": viagem.local_embarque,
            }
        dados["solicitacoes"].append(item)

    return dados


def anonimizar_paciente(paciente, executado_por=None):
    """Embaralha os dados identificáveis do paciente (nome, CPF, CNS, RG,
    contato) e desativa a conta — irreversível. As `SolicitacaoTFD` e
    viagens em si NÃO são apagadas (guarda de registro em saúde e
    estatística de gestão), só deixam de apontar para uma pessoa
    identificável. Retorna o identificador anônimo usado, para o
    registro de auditoria de quem executou a ação."""
    from auditoria.models import LogAcesso

    usuario = paciente.usuario
    identificador_anonimo = f"anonimizado-{uuid.uuid4().hex[:12]}"

    paciente.nome_completo = "Paciente anonimizado (LGPD)"
    paciente.cpf = ""
    paciente.cpf_hash = None
    paciente.cartao_sus = ""
    paciente.rg = ""
    paciente.nome_mae = ""
    paciente.telefone_contato = ""
    paciente.telefone_alternativo = ""
    paciente.cep = ""
    paciente.logradouro = ""
    paciente.numero = ""
    paciente.bairro = ""
    paciente.save()

    usuario.first_name = ""
    usuario.last_name = ""
    usuario.email = ""
    usuario.telefone = ""
    usuario.cpf = None
    usuario.cpf_hash = None
    usuario.username = identificador_anonimo
    usuario.is_active = False
    usuario.save()

    LogAcesso.objects.create(
        usuario=executado_por or usuario, recurso="ANONIMIZACAO_LGPD",
        detalhe=f"Paciente #{paciente.pk} anonimizado a pedido — novo identificador {identificador_anonimo}.",
    )
    return identificador_anonimo
