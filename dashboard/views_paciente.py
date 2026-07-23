import json

from django.contrib import messages
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views import View
from django.views.generic import TemplateView

from agenda.models import PassageiroViagem, ViagemProgramada
from core.mixins import RoleRequiredMixin
from pacientes.forms import EtapaContatoForm
from pacientes.services_lgpd import exportar_dados_paciente
from pacientes.wizard import obter_paciente
from solicitacoes import services
from solicitacoes.models import DocumentoAnexo, SolicitacaoTFD


def _estado_icone(condicao_validado, condicao_pendente=False):
    if condicao_validado:
        return "validado"
    return "pendente" if condicao_pendente else "neutro"


class PainelPacienteView(RoleRequiredMixin, TemplateView):
    """Dashboard do paciente (seção 3.7): status em destaque, lista de
    solicitações, grade de documentos e pendências com CTA direto."""

    template_name = "dashboard/painel_paciente.html"
    perfis_permitidos = ("PACIENTE",)

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        paciente = obter_paciente(self.request.user)
        solicitacoes = paciente.solicitacoes.exclude(
            status=SolicitacaoTFD.Status.RASCUNHO)
        destaque = solicitacoes.first()
        rascunho = paciente.solicitacoes.filter(
            status=SolicitacaoTFD.Status.RASCUNHO).first()

        documentos = []
        if destaque:
            laudo = getattr(destaque, "laudo", None)
            documentos = [
                {"tipo": "cartao-sus", "rotulo": "Cartão SUS",
                 "estado": _estado_icone(bool(paciente.cartao_sus))},
                {"tipo": "identidade", "rotulo": "Identidade",
                 "estado": _estado_icone(bool(paciente.documento_identidade))},
                {"tipo": "comprovante-residencia", "rotulo": "Residência",
                 "estado": _estado_icone(bool(paciente.comprovante_residencia))},
                {"tipo": "laudo-medico", "rotulo": "Laudo",
                 "estado": _estado_icone(
                     laudo and destaque.status not in (
                         SolicitacaoTFD.Status.DOCUMENTACAO_PENDENTE,),
                     condicao_pendente=bool(laudo))},
            ]
            for exame in destaque.documentos.filter(tipo_documento="EXAME"):
                documentos.append({
                    "tipo": "exame",
                    "rotulo": "Exame",
                    "estado": {
                        DocumentoAnexo.StatusValidacao.VALIDO: "validado",
                        DocumentoAnexo.StatusValidacao.PENDENTE: "pendente",
                        DocumentoAnexo.StatusValidacao.REJEITADO: "neutro",
                    }[exame.status_validacao],
                    "documento": exame,
                })

        passagens_paciente = PassageiroViagem.objects.filter(paciente=paciente)
        proxima_viagem = (
            passagens_paciente.filter(
                viagem_programada__status=ViagemProgramada.Status.AGENDADA,
                viagem_programada__data__gte=timezone.localdate(),
            )
            .select_related("viagem_programada")
            .order_by("viagem_programada__data", "viagem_programada__horario_saida")
            .first()
        )
        proxima_viagem = proxima_viagem.viagem_programada if proxima_viagem else None
        viagens_realizadas = passagens_paciente.filter(
            viagem_programada__status=ViagemProgramada.Status.REALIZADA).count()

        contexto.update({
            "paciente": paciente,
            "solicitacoes": solicitacoes,
            "destaque": destaque,
            "rascunho": rascunho,
            "documentos": documentos,
            "documentos_rejeitados": (
                destaque.documentos.filter(
                    status_validacao=DocumentoAnexo.StatusValidacao.REJEITADO)
                if destaque else []
            ),
            "kpi_viagens_realizadas": viagens_realizadas,
            "kpi_solicitacoes_total": solicitacoes.count(),
            "proxima_viagem": proxima_viagem,
            "tem_dispositivo_push": self.request.user.dispositivos_push.exists(),
        })
        return contexto


class ReenviarDocumentoView(RoleRequiredMixin, View):
    """Substitui APENAS o documento rejeitado; o resto do pedido fica intacto
    (regra 4.3). Quando não resta rejeição, o pedido volta para análise."""

    perfis_permitidos = ("PACIENTE",)

    def post(self, request, pk):
        documento = get_object_or_404(
            DocumentoAnexo, pk=pk,
            solicitacao__paciente__usuario=request.user,
        )
        arquivo = request.FILES.get("arquivo")
        if not arquivo:
            messages.error(request, "Escolha o arquivo antes de enviar.")
            return redirect("painel_paciente")
        documento.arquivo = arquivo
        documento.status_validacao = DocumentoAnexo.StatusValidacao.PENDENTE
        documento.motivo_rejeicao = ""
        documento.save()

        solicitacao = documento.solicitacao
        ainda_rejeitados = solicitacao.documentos.filter(
            status_validacao=DocumentoAnexo.StatusValidacao.REJEITADO).exists()
        if (solicitacao.status == SolicitacaoTFD.Status.DOCUMENTACAO_PENDENTE
                and not ainda_rejeitados):
            services.reenviar_documentacao(solicitacao, autor=request.user)
        messages.success(request, "Documento reenviado! A Secretaria vai conferir.")
        return redirect("painel_paciente")


class MeusDadosView(RoleRequiredMixin, View):
    """Atualiza endereço/telefone sem refazer o wizard inteiro (seção 3.7)."""

    perfis_permitidos = ("PACIENTE",)
    template_name = "dashboard/meus_dados.html"

    def get(self, request):
        paciente = obter_paciente(request.user)
        form = EtapaContatoForm(initial={
            campo: getattr(paciente, campo)
            for campo in EtapaContatoForm.base_fields
        })
        return render(request, self.template_name, {"form": form})

    def post(self, request):
        paciente = obter_paciente(request.user)
        form = EtapaContatoForm(request.POST)
        if not form.is_valid():
            return render(request, self.template_name, {"form": form})
        for campo, valor in form.cleaned_data.items():
            setattr(paciente, campo, valor)
        paciente.save()
        messages.success(request, "Seus dados foram atualizados.")
        return redirect("painel_paciente")


class ExportarMeusDadosView(RoleRequiredMixin, View):
    """Baixa todos os dados pessoais do paciente em um arquivo JSON
    (Fase 9, LGPD art. 18 — direito de acesso/portabilidade). Self-service:
    o próprio cidadão pode baixar a qualquer momento, sem depender de
    pedido à Secretaria."""

    perfis_permitidos = ("PACIENTE",)

    def get(self, request):
        paciente = obter_paciente(request.user)
        dados = exportar_dados_paciente(paciente)
        resposta = HttpResponse(
            json.dumps(dados, ensure_ascii=False, indent=2), content_type="application/json")
        resposta["Content-Disposition"] = 'attachment; filename="meus-dados-tfd.json"'
        return resposta
