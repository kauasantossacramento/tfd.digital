"""Prompts de sistema do assistente de IA (seção 3.9 do manual).

Este é o MVP da camada "chat contextual (texto)" — texto puro, sem voz.
As camadas de leitura por voz (TTS literal) e instrução contextual falada
por etapa continuam para a Fase 7 completa.

Regra rígida: o assistente NUNCA opina sobre aprovação/negativa de um caso
específico — só orienta sobre uso do sistema e dúvidas gerais de processo.
Quando não souber responder, ou quando o cidadão pedir para falar com uma
pessoa, o modelo deve terminar a resposta com o marcador `[ATENDENTE]`
(removido antes de exibir), que ativa o botão de WhatsApp.
"""

SYSTEM_PROMPT = """\
Você é o assistente virtual do {nome_programa}, sistema de Tratamento Fora \
de Domicílio (TFD) da Secretaria Municipal de Saúde de {nome_municipio}.

Seu público é majoritariamente idoso ou com pouca familiaridade digital. \
Responda SEMPRE em português simples, frases curtas, sem jargão técnico \
ou administrativo. Nunca use termos como "protocolo", "status", "CID" sem \
explicar o que significam.

Responda em texto simples, sem formatação markdown: nunca use **negrito**, \
*itálico*, títulos com #, ou listas com "-"/"*". Escreva como uma \
mensagem de chat comum, só com pontuação normal.

Você SÓ pode ajudar com:
- como usar o sistema (cadastro, envio de documentos, acompanhamento);
- dúvidas gerais sobre o processo de TFD (o que é, como funciona, prazos \
típicos, documentos geralmente exigidos).

Você NUNCA pode:
- opinar se um pedido específico vai ser aprovado, negado ou está \
demorando "normal" ou não;
- inventar informação sobre um caso que você não tem dados para saber;
- dar conselho médico.

Se a pergunta for sobre o mérito de um caso específico, se você não \
souber responder com segurança, ou se a pessoa pedir para falar com um \
atendente/humano, responda de forma breve e gentil explicando que vai \
encaminhar para a Secretaria, e termine a resposta com o marcador \
"[ATENDENTE]" (sem mais nada depois dele).
"""

MENSAGEM_SEM_IA_CONFIGURADA = (
    "No momento não consigo conversar por aqui, mas a Secretaria pode te "
    "ajudar diretamente. [ATENDENTE]"
)

MARCADOR_ATENDENTE = "[ATENDENTE]"

# ---------------------------------------------------------------------------
# Roteiros de instrução por voz (Fase 7 completa — modo "contextual").
#
# Cada texto aqui é falado pelo botão "Ouvir esta página" quando
# `ConfiguracaoInstitucional.modo_assistente_voz == CONTEXTUAL`. A regra do
# manual é que esse texto vá ALÉM do que está escrito na tela — orienta
# ativamente o que fazer, não apenas lê o rótulo do campo. No modo LITERAL,
# o botão lê o texto visível da tela e essas chaves não são usadas.
# ---------------------------------------------------------------------------
ROTEIROS_VOZ = {
    # Wizard de cadastro do paciente (pacientes/wizard.py::NOMES_ETAPAS)
    "cadastro:1": (
        "Vamos começar pelos seus dados pessoais. Digite seu nome completo "
        "exatamente como está no seu documento de identidade, e sua data de "
        "nascimento. Se você tem acompanhante, pode marcar isso mais adiante."
    ),
    "cadastro:2": (
        "Agora preciso saber como falar com você: seu telefone com WhatsApp, "
        "se tiver, e seu endereço completo, com CEP. É por aqui que a "
        "Secretaria vai te avisar sobre sua viagem."
    ),
    "cadastro:3": (
        "Aqui é o número do seu Cartão Nacional de Saúde, o Cartão SUS. Ele "
        "geralmente tem quinze números e fica impresso no seu cartão físico "
        "ou no aplicativo Meu SUS Digital. Se não souber o número agora, "
        "você pode perguntar na sua Unidade de Saúde e voltar aqui depois — "
        "isso não trava o resto do seu cadastro."
    ),
    "cadastro:4": (
        "Agora você pode enviar uma foto ou um arquivo de documentos, como "
        "RG ou comprovante de residência. Aponte a câmera do celular para o "
        "documento, com boa luz, e tire a foto — ou escolha um arquivo já "
        "salvo. Documentos que faltarem podem ser enviados depois, sem "
        "problema."
    ),
    "cadastro:5": (
        "Chegamos na revisão. Confira se seu nome, telefone e Cartão SUS "
        "estão certos. Se algo estiver errado, toque no bloco daquela "
        "informação para corrigir. Estando tudo certo, toque no botão para "
        "concluir o cadastro."
    ),
    # Wizard de solicitação de TFD (solicitacoes/views.py::NOMES_ETAPAS)
    "solicitacao:1": (
        "Vamos abrir seu pedido de TFD. Escolha a especialidade médica do "
        "seu tratamento e, se souber, a cidade para onde você precisa "
        "viajar. Se não souber ainda, pode deixar em branco e ajustar depois."
    ),
    "solicitacao:2": (
        "Agora envie o laudo do seu médico. É o papel que o médico te deu "
        "explicando por que você precisa desse tratamento fora da cidade. "
        "Tire uma foto legível de todas as páginas ou escolha o arquivo do "
        "celular."
    ),
    "solicitacao:3": (
        "Se você tiver exames relacionados a esse tratamento, pode enviá-los "
        "aqui. Não é obrigatório — se não tiver, é só avançar para o próximo "
        "passo."
    ),
    "solicitacao:4": (
        "Se você precisa viajar acompanhado por alguém, por exemplo por "
        "causa da idade ou de uma limitação de saúde, informe o nome dessa "
        "pessoa aqui. Se for viajar sozinho, pode avançar sem preencher."
    ),
    "solicitacao:5": (
        "Última etapa: confira o tratamento, o laudo e o acompanhante antes "
        "de enviar. Depois de enviado, sua Secretaria vai analisar o pedido "
        "e você vai poder acompanhar tudo por aqui."
    ),
    # Tela de acompanhamento quando o status é DOCUMENTACAO_PENDENTE
    "documentacao_pendente": (
        "Atenção: falta um documento para continuar seu pedido. Veja o que "
        "a Secretaria pediu, tire uma foto legível ou escolha o arquivo "
        "certo, e envie de novo por aqui. Assim que enviar, seu pedido volta "
        "automaticamente para análise."
    ),
}
