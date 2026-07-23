"""Monta o payload de uma `SolicitacaoTFD` no formato esperado pelo e-SUS
APS (Fase 10).

**Limitação de escopo, registrada explicitamente:** o manual de
desenvolvimento referencia um "documento de arquitetura anexo" e o
"manual LEDI APS" para o formato exato de campos — nenhum dos dois
estava disponível para esta implementação. A estrutura abaixo é uma
aproximação ilustrativa (CNS do paciente, CNES/CBO, tipo de
encaminhamento) para deixar toda a arquitetura pronta e testável — só o
mapeamento fino de campo por campo do LEDI APS real precisa ser ajustado
aqui assim que o documento de referência estiver disponível. Nenhum
outro módulo depende da forma exata deste dicionário além de
`services.enviar_solicitacao`, então esse ajuste fica isolado nesta
função quando chegar a hora.
"""


def montar_payload_ledi_aps(solicitacao):
    paciente = solicitacao.paciente
    return {
        "tipoRegistro": "ENCAMINHAMENTO_TFD",
        "paciente": {
            "cns": paciente.cartao_sus,
            "cpf": paciente.cpf,
            "nome": paciente.nome_completo,
            "dataNascimento": (
                paciente.data_nascimento.isoformat() if paciente.data_nascimento else None),
        },
        "encaminhamento": {
            "protocolo": solicitacao.protocolo,
            "especialidade": str(solicitacao.especialidade) if solicitacao.especialidade_id else None,
            "cidadeDestino": solicitacao.cidade_destino,
            "dataSolicitacao": solicitacao.data_criacao.date().isoformat(),
            "status": solicitacao.status,
        },
    }
