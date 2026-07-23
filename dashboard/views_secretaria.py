import datetime

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db.models import Count
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views import View
from django.views.generic import ListView

from agenda.models import Veiculo, Viagem
from agenda.relatorio import gerar_manifesto_pdf
from auditoria.models import LogAcesso
from core.mixins import RoleRequiredMixin
from solicitacoes import services
from solicitacoes.models import DocumentoAnexo, Especialidade, SolicitacaoTFD
from tenant_config.models import ConfiguracaoInstitucional

PERFIS_SECRETARIA = ("ATENDENTE", "AUDITOR", "GESTOR", "ADMIN_DEV")
PERFIS_DECISAO = ("AUDITOR", "GESTOR")  # únicos que aprovam/negam (seção 5)

STATUS_FILA = (
    SolicitacaoTFD.Status.AGUARDANDO_ANALISE,
    SolicitacaoTFD.Status.EM_ANALISE,
    SolicitacaoTFD.Status.DOCUMENTACAO_PENDENTE,
    SolicitacaoTFD.Status.APROVADO,
    SolicitacaoTFD.Status.AGENDADO,
)


class FilaTrabalhoView(RoleRequiredMixin, ListView):
    """Fila de trabalho da secretaria com filtros (seção 3.8)."""

    template_name = "dashboard/secretaria_fila.html"
    context_object_name = "solicitacoes"
    perfis_permitidos = PERFIS_SECRETARIA
    paginate_by = 25

    def get_queryset(self):
        fila = (
            SolicitacaoTFD.objects.exclude(status=SolicitacaoTFD.Status.RASCUNHO)
            .select_related("paciente", "especialidade", "responsavel_analise")
        )
        status = self.request.GET.get("status")
        if status:
            fila = fila.filter(status=status)
        especialidade = self.request.GET.get("especialidade")
        if especialidade:
            fila = fila.filter(especialidade_id=especialidade)
        responsavel = self.request.GET.get("responsavel")
        if responsavel == "meus":
            fila = fila.filter(responsavel_analise=self.request.user)
        return fila.order_by("data_criacao")  # mais antigo primeiro (urgência de fila)

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        contagens = dict(
            SolicitacaoTFD.objects.exclude(status=SolicitacaoTFD.Status.RASCUNHO)
            .values_list("status").annotate(total=Count("id"))
        )
        contexto.update({
            "contagens": contagens,
            "status_fila": [(status, SolicitacaoTFD.Status(status).label) for status in STATUS_FILA],
            "especialidades": Especialidade.objects.filter(ativo=True),
            "filtro_status": self.request.GET.get("status", ""),
            "filtro_especialidade": self.request.GET.get("especialidade", ""),
            "filtro_responsavel": self.request.GET.get("responsavel", ""),
        })
        return contexto


class AnaliseSolicitacaoView(RoleRequiredMixin, View):
    """Tela de análise: laudo embutido, checklist de documentos e ações."""

    perfis_permitidos = PERFIS_SECRETARIA
    template_name = "dashboard/secretaria_analise.html"

    def get(self, request, pk):
        solicitacao = get_object_or_404(
            SolicitacaoTFD.objects.select_related("paciente", "especialidade"), pk=pk)
        laudo = getattr(solicitacao, "laudo", None)
        if laudo:
            # regra 4.5: leitura de dado sensível de saúde é auditada
            LogAcesso.objects.create(
                usuario=request.user, solicitacao=solicitacao,
                recurso="LAUDO_MEDICO", detalhe=f"Análise do pedido {solicitacao.protocolo}",
            )
        return render(request, self.template_name, {
            "solicitacao": solicitacao,
            "laudo": laudo,
            "documentos": solicitacao.documentos.all(),
            "acompanhante": solicitacao.acompanhantes.first(),
            "pode_decidir": request.user.tipo_perfil in PERFIS_DECISAO,
            "pode_triar": solicitacao.status == SolicitacaoTFD.Status.AGUARDANDO_ANALISE,
        })

    def post(self, request, pk):
        """Salva observações internas (não gera transição)."""
        solicitacao = get_object_or_404(SolicitacaoTFD, pk=pk)
        solicitacao.observacoes_internas = request.POST.get("observacoes_internas", "")
        solicitacao.save(update_fields=["observacoes_internas"])
        messages.success(request, "Observações internas salvas.")
        return redirect("secretaria_analise", pk=pk)


class AcaoSolicitacaoView(RoleRequiredMixin, View):
    """Ações de transição da secretaria; aprovar/negar restritos (seção 5)."""

    perfis_permitidos = PERFIS_SECRETARIA

    def post(self, request, pk, acao):
        solicitacao = get_object_or_404(SolicitacaoTFD, pk=pk)
        justificativa = (request.POST.get("justificativa") or "").strip()
        try:
            if acao == "triar":
                services.iniciar_analise(solicitacao, request.user)
                messages.success(request, f"{solicitacao.protocolo} está agora em análise com você.")
            elif acao == "aprovar":
                self._exigir_decisao(request)
                services.aprovar(solicitacao, request.user)
                messages.success(request, f"{solicitacao.protocolo} aprovado. Paciente notificado.")
            elif acao == "pendencia":
                if not justificativa:
                    messages.error(request, "Descreva exatamente qual documento está faltando.")
                    return redirect("secretaria_analise", pk=pk)
                services.solicitar_documentacao(solicitacao, request.user, justificativa)
                messages.success(request, "Pendência registrada. Paciente notificado do que falta.")
            elif acao == "negar":
                self._exigir_decisao(request)
                if not justificativa:
                    messages.error(request, "O motivo da negativa é obrigatório.")
                    return redirect("secretaria_analise", pk=pk)
                services.negar(solicitacao, request.user, justificativa)
                messages.success(request, f"{solicitacao.protocolo} negado. Paciente notificado do motivo.")
            else:
                messages.error(request, "Ação desconhecida.")
        except services.TransicaoInvalida:
            messages.error(
                request,
                "Essa ação não é possível no estado atual do pedido "
                f"({solicitacao.get_status_display()}).",
            )
        return redirect("secretaria_analise", pk=pk)

    def _exigir_decisao(self, request):
        if request.user.tipo_perfil not in PERFIS_DECISAO:
            raise PermissionDenied


class ValidarDocumentoView(RoleRequiredMixin, View):
    """Checklist: marca cada documento como Válido ou Rejeitado (com motivo)."""

    perfis_permitidos = PERFIS_SECRETARIA

    def post(self, request, pk):
        documento = get_object_or_404(DocumentoAnexo, pk=pk)
        decisao = request.POST.get("decisao")
        if decisao == "valido":
            documento.status_validacao = DocumentoAnexo.StatusValidacao.VALIDO
            documento.motivo_rejeicao = ""
        elif decisao == "rejeitado":
            motivo = (request.POST.get("motivo") or "").strip()
            if not motivo:
                messages.error(request, "Explique por que o documento foi rejeitado — o paciente vai ler isso.")
                return redirect("secretaria_analise", pk=documento.solicitacao_id)
            documento.status_validacao = DocumentoAnexo.StatusValidacao.REJEITADO
            documento.motivo_rejeicao = motivo
        documento.save()
        return redirect("secretaria_analise", pk=documento.solicitacao_id)


class ViagensPorVeiculoView(RoleRequiredMixin, View):
    """"Quem vai em qual veículo": escolhe veículo + data e vê a lista de
    passageiros, com botão de emitir o manifesto em PDF."""

    perfis_permitidos = PERFIS_SECRETARIA
    template_name = "dashboard/secretaria_viagens_veiculo.html"

    def get(self, request):
        veiculo_id = request.GET.get("veiculo")
        data_str = request.GET.get("data")
        data_viagem = self._parse_data(data_str) or timezone.localdate()

        viagens = []
        veiculo = None
        if veiculo_id:
            veiculo = get_object_or_404(Veiculo, pk=veiculo_id)
            viagens = (
                Viagem.objects.filter(veiculo=veiculo, data_viagem=data_viagem)
                .select_related("solicitacao__paciente")
                .order_by("horario_saida")
            )

        return render(request, self.template_name, {
            "veiculos": Veiculo.objects.filter(ativo=True),
            "veiculo_selecionado": veiculo,
            "data_viagem": data_viagem,
            "viagens": viagens,
        })

    @staticmethod
    def _parse_data(valor):
        if not valor:
            return None
        try:
            return datetime.date.fromisoformat(valor)
        except ValueError:
            return None


class RelatorioManifestoPDFView(RoleRequiredMixin, View):
    """Gera o PDF do manifesto de passageiros de um veículo numa data."""

    perfis_permitidos = PERFIS_SECRETARIA

    def get(self, request, veiculo_id):
        veiculo = get_object_or_404(Veiculo, pk=veiculo_id)
        data_viagem = ViagensPorVeiculoView._parse_data(request.GET.get("data")) or timezone.localdate()
        viagens = (
            Viagem.objects.filter(veiculo=veiculo, data_viagem=data_viagem)
            .select_related("solicitacao__paciente")
            .order_by("horario_saida")
        )
        pdf_bytes = gerar_manifesto_pdf(veiculo, data_viagem, viagens, ConfiguracaoInstitucional.obter())
        resposta = HttpResponse(pdf_bytes, content_type="application/pdf")
        nome_arquivo = f"manifesto-{veiculo.placa}-{data_viagem:%Y-%m-%d}.pdf"
        resposta["Content-Disposition"] = f'inline; filename="{nome_arquivo}"'
        return resposta


class HistoricoViagensView(RoleRequiredMixin, ListView):
    """Histórico de viagens (passadas ou de qualquer status), filtrável
    por veículo ou paciente."""

    perfis_permitidos = PERFIS_SECRETARIA
    template_name = "dashboard/secretaria_historico_viagens.html"
    context_object_name = "viagens"
    paginate_by = 30

    def get_queryset(self):
        viagens = (
            Viagem.objects.select_related("solicitacao__paciente", "veiculo")
            .order_by("-data_viagem", "-horario_saida")
        )
        veiculo_id = self.request.GET.get("veiculo")
        if veiculo_id:
            viagens = viagens.filter(veiculo_id=veiculo_id)
        paciente_nome = self.request.GET.get("paciente")
        if paciente_nome:
            viagens = viagens.filter(solicitacao__paciente__nome_completo__icontains=paciente_nome)
        return viagens

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        contexto.update({
            "veiculos": Veiculo.objects.all(),
            "filtro_veiculo": self.request.GET.get("veiculo", ""),
            "filtro_paciente": self.request.GET.get("paciente", ""),
        })
        return contexto
