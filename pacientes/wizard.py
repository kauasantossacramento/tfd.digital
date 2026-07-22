"""Orquestração do wizard de cadastro (seção 3.5 do manual).

Regra de ouro: NADA SE PERDE. A cada "Próximo", os campos validados vão para
`Paciente.rascunho_wizard_dados` (JSON) e `rascunho_wizard_step`; arquivos da
Etapa 4 são salvos direto no model (arquivo não cabe em JSON). Ao concluir,
o rascunho vira o cadastro definitivo e `cadastro_completo=True`.
"""
from .forms import (
    EtapaContatoForm,
    EtapaDocumentosForm,
    EtapaIdentificacaoForm,
    EtapaSUSForm,
)
from .models import Paciente

ETAPA_REVISAO = 5

ETAPAS = {
    1: {"form": EtapaIdentificacaoForm, "template": "pacientes/etapas/identificacao.html"},
    2: {"form": EtapaContatoForm, "template": "pacientes/etapas/contato.html"},
    3: {"form": EtapaSUSForm, "template": "pacientes/etapas/sus.html"},
    4: {"form": EtapaDocumentosForm, "template": "pacientes/etapas/documentos.html"},
    5: {"form": None, "template": "pacientes/etapas/revisao.html"},
}

NOMES_ETAPAS = ["Identificação", "Contato", "Cartão SUS", "Documentos", "Revisão"]
ICONES_ETAPAS = ["identidade", "endereco", "cartao-sus", "identidade", "protocolo"]


def obter_paciente(usuario) -> Paciente:
    paciente, criado = Paciente.objects.get_or_create(usuario=usuario)
    if criado and usuario.cpf:
        # CPF já validado no cadastro da conta entra como sugestão da Etapa 1
        paciente.rascunho_wizard_dados = {"cpf": usuario.cpf}
        nome = usuario.get_full_name()
        if nome:
            paciente.rascunho_wizard_dados["nome_completo"] = nome
        paciente.save(update_fields=["rascunho_wizard_dados"])
    return paciente


def form_da_etapa(etapa: int, paciente: Paciente, data=None, files=None):
    classe = ETAPAS[etapa]["form"]
    if classe is None:
        return None
    kwargs = {}
    if classe is EtapaDocumentosForm:
        kwargs["paciente"] = paciente
    if data is not None:
        return classe(data, files, **kwargs)
    return classe(initial=paciente.rascunho_wizard_dados, **kwargs)


def salvar_etapa(paciente: Paciente, etapa: int, form) -> None:
    """Persiste o rascunho da etapa e avança o ponteiro de retomada."""
    dados = dict(paciente.rascunho_wizard_dados)
    for campo, valor in form.cleaned_data.items():
        if hasattr(valor, "read"):  # arquivo: vai direto para o model
            setattr(paciente, campo, valor)
        elif valor is not None:
            dados[campo] = valor
    paciente.rascunho_wizard_dados = dados
    paciente.rascunho_wizard_step = min(etapa + 1, ETAPA_REVISAO)
    paciente.save()


def concluir_cadastro(paciente: Paciente) -> tuple[bool, list[str]]:
    """Valida o rascunho completo e efetiva o cadastro. Retorna (ok, pendências)."""
    pendencias = []
    dados = paciente.rascunho_wizard_dados
    for etapa in (1, 2, 3):
        form = ETAPAS[etapa]["form"](dados)
        if not form.is_valid():
            pendencias.append(NOMES_ETAPAS[etapa - 1])
    if not (paciente.documento_identidade and paciente.comprovante_residencia):
        pendencias.append(NOMES_ETAPAS[3])
    if pendencias:
        return False, pendencias

    campos_modelo = {campo.name for campo in Paciente._meta.get_fields()}
    for campo, valor in dados.items():
        if campo in campos_modelo:
            setattr(paciente, campo, valor)
    paciente.cadastro_completo = True
    paciente.rascunho_wizard_dados = {}
    paciente.rascunho_wizard_step = 1
    paciente.save()
    return True, []
