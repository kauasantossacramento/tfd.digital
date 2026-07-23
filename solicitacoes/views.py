from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import get_object_or_404, redirect, render
from django.views import View
from django.views.generic import DetailView

from ia_assistente.prompts import ROTEIROS_VOZ
from pacientes.wizard import obter_paciente

from . import services
from .forms import (
    EtapaAcompanhanteForm,
    EtapaExamesForm,
    EtapaLaudoForm,
    EtapaTratamentoForm,
)
from .models import DocumentoAnexo, LaudoMedico, SolicitacaoTFD

NOMES_ETAPAS = ["Tratamento", "Laudo médico", "Exames", "Acompanhante", "Revisão"]
ICONES_ETAPAS = ["protocolo", "laudo-medico", "exame", "acompanhante", "protocolo"]
TOTAL_ETAPAS = 5


class NovaSolicitacaoView(LoginRequiredMixin, View):
    """Cria (ou retoma) o rascunho de solicitação e entra no wizard."""

    def get(self, request):
        paciente = obter_paciente(request.user)
        if not paciente.cadastro_completo:
            messages.info(request, "Antes de pedir o TFD, complete seu cadastro. É rapidinho.")
            return redirect("cadastro_paciente")
        rascunho = paciente.solicitacoes.filter(
            status=SolicitacaoTFD.Status.RASCUNHO).first()
        if rascunho is None:
            rascunho = SolicitacaoTFD.objects.create(
                paciente=paciente, cidade_origem=paciente.cidade)
        return redirect("solicitacao_etapa", pk=rascunho.pk, etapa=rascunho.rascunho_etapa)


class SolicitacaoEtapaView(LoginRequiredMixin, View):
    """Wizard de solicitação em 5 etapas (seção 3.6), uma tarefa por tela."""

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return super().dispatch(request, *args, **kwargs)
        self.solicitacao = get_object_or_404(
            SolicitacaoTFD,
            pk=kwargs["pk"],
            paciente__usuario=request.user,
            status=SolicitacaoTFD.Status.RASCUNHO,
        )
        return super().dispatch(request, *args, **kwargs)

    def get(self, request, pk, etapa):
        if etapa < 1 or etapa > TOTAL_ETAPAS:
            return redirect("solicitacao_etapa", pk=pk, etapa=1)
        if etapa > self.solicitacao.rascunho_etapa:
            return redirect("solicitacao_etapa", pk=pk, etapa=self.solicitacao.rascunho_etapa)
        return self._render(request, etapa, self._form(etapa))

    def post(self, request, pk, etapa):
        if etapa == 5:
            return self._enviar(request)
        form = self._form(etapa, data=request.POST, files=request.FILES)
        if form is not None and not form.is_valid():
            return self._render(request, etapa, form)
        self._salvar(etapa, form, request)
        destino = 5 if request.POST.get("voltar_para_revisao") else etapa + 1
        self.solicitacao.rascunho_etapa = max(self.solicitacao.rascunho_etapa, destino)
        self.solicitacao.save(update_fields=["rascunho_etapa"])
        return redirect("solicitacao_etapa", pk=pk, etapa=destino)

    # ------------------------------------------------------------------
    def _form(self, etapa, data=None, files=None):
        solicitacao = self.solicitacao
        if etapa == 1:
            return EtapaTratamentoForm(data, instance=solicitacao)
        if etapa == 2:
            laudo = LaudoMedico.objects.filter(solicitacao=solicitacao).first()
            return EtapaLaudoForm(data, files, instance=laudo)
        if etapa == 3:
            return EtapaExamesForm(data, files)
        if etapa == 4:
            return EtapaAcompanhanteForm(
                data, instance=solicitacao,
                obrigatorio=solicitacao.paciente.acompanhante_obrigatorio,
            )
        return None

    def _salvar(self, etapa, form, request):
        if etapa == 1:
            form.save()
        elif etapa == 2:
            laudo = form.save(commit=False)
            laudo.solicitacao = self.solicitacao
            laudo.save()
        elif etapa == 3:
            for arquivo in request.FILES.getlist("exames"):
                DocumentoAnexo.objects.create(
                    solicitacao=self.solicitacao,
                    tipo_documento=DocumentoAnexo.Tipo.EXAME,
                    arquivo=arquivo,
                )
        elif etapa == 4:
            form.save()
            form.salvar_acompanhante(self.solicitacao)

    def _enviar(self, request):
        solicitacao = self.solicitacao
        pendencias = []
        if not solicitacao.especialidade_id:
            pendencias.append(NOMES_ETAPAS[0])
        if not LaudoMedico.objects.filter(solicitacao=solicitacao).exists():
            pendencias.append(NOMES_ETAPAS[1])
        if pendencias:
            messages.error(
                request,
                "Antes de enviar, complete: " + ", ".join(pendencias) + ".",
            )
            return redirect("solicitacao_etapa", pk=solicitacao.pk, etapa=5)
        services.enviar(solicitacao, autor=request.user)
        messages.success(
            request,
            f"Pedido enviado! Guarde seu protocolo: {solicitacao.protocolo}. "
            "Vamos te avisar de cada novidade por aqui.",
        )
        return redirect("solicitacao_detalhe", pk=solicitacao.pk)

    def _render(self, request, etapa, form):
        solicitacao = self.solicitacao
        return render(request, f"solicitacoes/etapas/etapa{etapa}.html", {
            "form": form,
            "solicitacao": solicitacao,
            "etapa": etapa,
            "total_etapas": TOTAL_ETAPAS,
            "nomes_etapas": NOMES_ETAPAS,
            "icones_etapas": ICONES_ETAPAS,
            "nome_etapa": NOMES_ETAPAS[etapa - 1],
            "laudo": LaudoMedico.objects.filter(solicitacao=solicitacao).first(),
            "exames": solicitacao.documentos.filter(tipo_documento="EXAME"),
            "acompanhante": solicitacao.acompanhantes.first(),
            "acompanhante_obrigatorio": solicitacao.paciente.acompanhante_obrigatorio,
            "voltar_para_revisao": request.GET.get("de") == "revisao",
            "instrucao_voz": ROTEIROS_VOZ.get(f"solicitacao:{etapa}", ""),
        })


class SolicitacaoDetalheView(LoginRequiredMixin, DetailView):
    """Detalhe com timeline — versão do paciente (Fase 4 amplia o dashboard)."""

    template_name = "solicitacoes/detalhe.html"
    context_object_name = "solicitacao"

    def get_queryset(self):
        return SolicitacaoTFD.objects.filter(paciente__usuario=self.request.user)

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        if self.object.status == SolicitacaoTFD.Status.DOCUMENTACAO_PENDENTE:
            contexto["instrucao_voz"] = ROTEIROS_VOZ.get("documentacao_pendente", "")
        return contexto
