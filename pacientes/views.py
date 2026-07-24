from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import redirect, render
from django.views import View

from ia_assistente.prompts import ROTEIROS_VOZ

from . import wizard
from .wizard import ETAPA_REVISAO, ETAPAS, ICONES_ETAPAS, NOMES_ETAPAS


class RetomadaCadastroView(LoginRequiredMixin, View):
    """Entrada do wizard: novo cadastro, retomada de rascunho ou já concluído."""

    def get(self, request):
        paciente = wizard.obter_paciente(request.user)
        if paciente.cadastro_completo:
            return redirect("painel_paciente")
        tem_rascunho = paciente.rascunho_wizard_step > 1 or bool(paciente.rascunho_wizard_dados)
        if tem_rascunho:
            return render(request, "pacientes/retomada.html", {
                "paciente": paciente,
                "etapa": paciente.rascunho_wizard_step,
                "nome_etapa": NOMES_ETAPAS[paciente.rascunho_wizard_step - 1],
                "nomes_etapas": NOMES_ETAPAS,
                "icones_etapas": ICONES_ETAPAS,
            })
        return redirect("wizard_etapa", etapa=1)

    def post(self, request):
        paciente = wizard.obter_paciente(request.user)
        if request.POST.get("acao") == "recomecar":
            paciente.rascunho_wizard_dados = {}
            paciente.rascunho_wizard_step = 1
            paciente.save()
            return redirect("wizard_etapa", etapa=1)
        return redirect("wizard_etapa", etapa=paciente.rascunho_wizard_step)


class CadastroConcluidoView(LoginRequiredMixin, View):
    """Tela de transição logo após concluir o cadastro (seção 3.5): pergunta
    se a pessoa quer aproveitar e já fazer a solicitação de TFD agora, ou
    prefere ver o painel primeiro — nunca força, só oferece o caminho."""

    def get(self, request):
        paciente = wizard.obter_paciente(request.user)
        if not paciente.cadastro_completo:
            return redirect("cadastro_paciente")
        return render(request, "pacientes/cadastro_concluido.html")


class WizardEtapaView(LoginRequiredMixin, View):
    """Uma tela por etapa, com salvamento de rascunho a cada 'Próximo' (seção 3.5)."""

    def _paciente(self, request):
        return wizard.obter_paciente(request.user)

    def get(self, request, etapa: int):
        paciente = self._paciente(request)
        if paciente.cadastro_completo:
            return redirect("painel_paciente")
        if etapa not in ETAPAS:
            return redirect("cadastro_paciente")
        # não deixa pular para etapa ainda não alcançada
        if etapa > paciente.rascunho_wizard_step:
            return redirect("wizard_etapa", etapa=paciente.rascunho_wizard_step)
        contexto = self._contexto(paciente, etapa, wizard.form_da_etapa(etapa, paciente))
        return render(request, ETAPAS[etapa]["template"], contexto)

    def post(self, request, etapa: int):
        paciente = self._paciente(request)
        if etapa == ETAPA_REVISAO:
            ok, pendencias = wizard.concluir_cadastro(paciente)
            if ok:
                return redirect("cadastro_concluido")
            messages.error(
                request,
                "Ainda falta completar: " + ", ".join(pendencias) + ". Toque no bloco para corrigir.",
            )
            return redirect("wizard_etapa", etapa=ETAPA_REVISAO)

        form = wizard.form_da_etapa(etapa, paciente, data=request.POST, files=request.FILES)
        if form.is_valid():
            wizard.salvar_etapa(paciente, etapa, form)
            destino = ETAPA_REVISAO if request.POST.get("voltar_para_revisao") else etapa + 1
            return redirect("wizard_etapa", etapa=destino)
        return render(request, ETAPAS[etapa]["template"], self._contexto(paciente, etapa, form))

    def _contexto(self, paciente, etapa, form):
        return {
            "form": form,
            "paciente": paciente,
            "etapa": etapa,
            "total_etapas": len(ETAPAS),
            "nomes_etapas": NOMES_ETAPAS,
            "icones_etapas": ICONES_ETAPAS,
            "nome_etapa": NOMES_ETAPAS[etapa - 1],
            "dados": paciente.rascunho_wizard_dados,
            "voltar_para_revisao": self.request.GET.get("de") == "revisao",
            "instrucao_voz": ROTEIROS_VOZ.get(f"cadastro:{etapa}", ""),
        }
