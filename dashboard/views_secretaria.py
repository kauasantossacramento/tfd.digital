import calendar
import datetime
import re

from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Count
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views import View
from django.views.generic import ListView

from agenda import services as agenda_services
from agenda.models import Motorista, PassageiroViagem, Veiculo, ViagemProgramada
from agenda.relatorio import gerar_manifesto_pdf
from auditoria.models import LogAcesso
from core.mixins import RoleRequiredMixin
from core.validators import validar_cpf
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


def _parse_data(valor):
    if not valor:
        return None
    try:
        return datetime.date.fromisoformat(valor)
    except ValueError:
        return None


class VeiculosView(RoleRequiredMixin, View):
    """Cadastro de veículos: lista + formulário de criação numa só tela."""

    perfis_permitidos = PERFIS_SECRETARIA
    template_name = "dashboard/secretaria_veiculos.html"

    def get(self, request):
        return render(request, self.template_name, {"veiculos": Veiculo.objects.all()})

    def post(self, request):
        placa = (request.POST.get("placa") or "").strip().upper()
        if not placa:
            messages.error(request, "Informe a placa do veículo.")
            return redirect("secretaria_veiculos")
        Veiculo.objects.create(
            placa=placa,
            modelo=(request.POST.get("modelo") or "").strip(),
            capacidade=int(request.POST.get("capacidade") or 4),
        )
        messages.success(request, f"Veículo {placa} cadastrado.")
        return redirect("secretaria_veiculos")


class EditarVeiculoView(RoleRequiredMixin, View):
    perfis_permitidos = PERFIS_SECRETARIA

    def post(self, request, pk):
        veiculo = get_object_or_404(Veiculo, pk=pk)
        if request.POST.get("acao") == "alternar_ativo":
            veiculo.ativo = not veiculo.ativo
            veiculo.save(update_fields=["ativo"])
        return redirect("secretaria_veiculos")


class MotoristasView(RoleRequiredMixin, View):
    """Cadastro de motoristas: lista + formulário de criação numa só tela."""

    perfis_permitidos = PERFIS_SECRETARIA
    template_name = "dashboard/secretaria_motoristas.html"

    def get(self, request):
        return render(request, self.template_name, {"motoristas": Motorista.objects.all()})

    def post(self, request):
        nome = (request.POST.get("nome") or "").strip()
        if not nome:
            messages.error(request, "Informe o nome do motorista.")
            return redirect("secretaria_motoristas")
        Motorista.objects.create(
            nome=nome,
            telefone=(request.POST.get("telefone") or "").strip(),
            cnh=(request.POST.get("cnh") or "").strip(),
        )
        messages.success(request, f"Motorista {nome} cadastrado.")
        return redirect("secretaria_motoristas")


class EditarMotoristaView(RoleRequiredMixin, View):
    perfis_permitidos = PERFIS_SECRETARIA

    def post(self, request, pk):
        motorista = get_object_or_404(Motorista, pk=pk)
        if request.POST.get("acao") == "alternar_ativo":
            motorista.ativo = not motorista.ativo
            motorista.save(update_fields=["ativo"])
        return redirect("secretaria_motoristas")


class CalendarioViagensView(RoleRequiredMixin, View):
    """Calendário mensal (server-rendered, sem biblioteca JS) das viagens
    já programadas, com atalho para criar uma nova em qualquer dia."""

    perfis_permitidos = PERFIS_SECRETARIA
    template_name = "dashboard/secretaria_calendario.html"

    MESES_PT = [
        "", "Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho",
        "Julho", "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro",
    ]

    def get(self, request):
        hoje = timezone.localdate()
        mes_str = request.GET.get("mes")
        try:
            ano, mes = (int(parte) for parte in mes_str.split("-"))
        except (ValueError, AttributeError):
            ano, mes = hoje.year, hoje.month

        primeiro_dia = datetime.date(ano, mes, 1)
        mes_anterior = (primeiro_dia - datetime.timedelta(days=1)).replace(day=1)
        if mes == 12:
            mes_seguinte = datetime.date(ano + 1, 1, 1)
        else:
            mes_seguinte = datetime.date(ano, mes + 1, 1)

        calendario = calendar.Calendar(firstweekday=6)  # domingo primeiro
        semanas = calendario.monthdatescalendar(ano, mes)

        viagens_do_mes = (
            ViagemProgramada.objects.filter(data__year=ano, data__month=mes)
            .select_related("veiculo", "motorista")
            .order_by("horario_saida")
        )
        viagens_por_dia = {}
        for viagem in viagens_do_mes:
            viagens_por_dia.setdefault(viagem.data, []).append(viagem)

        return render(request, self.template_name, {
            "semanas": semanas,
            "viagens_por_dia": viagens_por_dia,
            "mes_atual": primeiro_dia,
            "nome_mes": self.MESES_PT[mes],
            "mes_anterior": f"{mes_anterior.year}-{mes_anterior.month:02d}",
            "mes_seguinte": f"{mes_seguinte.year}-{mes_seguinte.month:02d}",
            "hoje": hoje,
        })


class CriarViagemProgramadaView(RoleRequiredMixin, View):
    perfis_permitidos = PERFIS_SECRETARIA
    template_name = "dashboard/secretaria_criar_viagem.html"

    def get(self, request):
        return render(request, self.template_name, {
            "veiculos": Veiculo.objects.filter(ativo=True),
            "motoristas": Motorista.objects.filter(ativo=True),
            "data_sugerida": request.GET.get("data", ""),
        })

    def post(self, request):
        veiculo = get_object_or_404(Veiculo, pk=request.POST.get("veiculo"))
        motorista = get_object_or_404(Motorista, pk=request.POST.get("motorista"))
        data_viagem = _parse_data(request.POST.get("data"))
        if not data_viagem:
            messages.error(request, "Informe uma data válida.")
            return redirect("secretaria_criar_viagem")

        try:
            horario_saida = datetime.time.fromisoformat(request.POST.get("horario_saida") or "07:00")
        except ValueError:
            messages.error(request, "Informe um horário válido.")
            return redirect("secretaria_criar_viagem")

        viagem = ViagemProgramada.objects.create(
            veiculo=veiculo, motorista=motorista, data=data_viagem,
            horario_saida=horario_saida,
            local_embarque=(request.POST.get("local_embarque") or "").strip(),
            criado_por=request.user,
        )
        messages.success(request, "Viagem criada! Agora adicione os passageiros.")
        return redirect("secretaria_detalhe_viagem", pk=viagem.pk)


class DetalheViagemProgramadaView(RoleRequiredMixin, View):
    perfis_permitidos = PERFIS_SECRETARIA
    template_name = "dashboard/secretaria_detalhe_viagem.html"

    def get(self, request, pk):
        viagem = get_object_or_404(
            ViagemProgramada.objects.select_related("veiculo", "motorista"), pk=pk)
        solicitacoes_disponiveis = SolicitacaoTFD.objects.filter(
            status=SolicitacaoTFD.Status.APROVADO, passageiro_viagem__isnull=True,
        ).select_related("paciente")
        return render(request, self.template_name, {
            "viagem": viagem,
            "passageiros": viagem.passageiros.all(),
            "solicitacoes_disponiveis": solicitacoes_disponiveis,
        })


class AdicionarPassageiroView(RoleRequiredMixin, View):
    perfis_permitidos = PERFIS_SECRETARIA

    def post(self, request, pk):
        viagem = get_object_or_404(ViagemProgramada, pk=pk)
        try:
            if request.POST.get("origem") == "solicitacao":
                solicitacao = get_object_or_404(SolicitacaoTFD, pk=request.POST.get("solicitacao"))
                agenda_services.adicionar_passageiro_de_solicitacao(viagem, solicitacao, request.user)
                messages.success(request, f"{solicitacao.paciente.nome_completo} adicionado(a) à viagem.")
            else:
                nome = (request.POST.get("nome") or "").strip()
                cpf = re.sub(r"\D", "", request.POST.get("cpf") or "")
                if not nome:
                    messages.error(request, "Informe o nome do passageiro.")
                    return redirect("secretaria_detalhe_viagem", pk=pk)
                if cpf:
                    try:
                        validar_cpf(cpf)
                    except ValidationError:
                        messages.error(request, "CPF inválido. Confira os números ou deixe em branco.")
                        return redirect("secretaria_detalhe_viagem", pk=pk)
                agenda_services.adicionar_passageiro_manual(
                    viagem, nome, cpf, (request.POST.get("telefone") or "").strip())
                messages.success(request, f"{nome} adicionado(a) à viagem.")
        except (agenda_services.SemVagaDisponivel, agenda_services.PassageiroJaAlocado) as erro:
            messages.error(request, str(erro))
        except services.TransicaoInvalida:
            messages.error(request, "Esta solicitação não pode ser agendada no estado atual dela.")
        return redirect("secretaria_detalhe_viagem", pk=pk)


class RemoverPassageiroView(RoleRequiredMixin, View):
    perfis_permitidos = PERFIS_SECRETARIA

    def post(self, request, pk, passageiro_id):
        passageiro = get_object_or_404(PassageiroViagem, pk=passageiro_id, viagem_programada_id=pk)
        passageiro.delete()
        messages.success(request, "Passageiro removido. A vaga foi liberada.")
        return redirect("secretaria_detalhe_viagem", pk=pk)


class RelatorioManifestoPDFView(RoleRequiredMixin, View):
    """Gera o PDF do manifesto de passageiros de uma viagem programada."""

    perfis_permitidos = PERFIS_SECRETARIA

    def get(self, request, pk):
        viagem = get_object_or_404(
            ViagemProgramada.objects.select_related("veiculo", "motorista"), pk=pk)
        pdf_bytes = gerar_manifesto_pdf(viagem, ConfiguracaoInstitucional.obter())
        resposta = HttpResponse(pdf_bytes, content_type="application/pdf")
        nome_arquivo = f"manifesto-{viagem.veiculo.placa}-{viagem.data:%Y-%m-%d}.pdf"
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
            ViagemProgramada.objects.select_related("veiculo", "motorista")
            .order_by("-data", "-horario_saida")
        )
        veiculo_id = self.request.GET.get("veiculo")
        if veiculo_id:
            viagens = viagens.filter(veiculo_id=veiculo_id)
        paciente_nome = self.request.GET.get("paciente")
        if paciente_nome:
            viagens = viagens.filter(
                passageiros__nome_manual__icontains=paciente_nome,
            ) | viagens.filter(
                passageiros__solicitacao__paciente__nome_completo__icontains=paciente_nome,
            )
        return viagens.distinct()

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        contexto.update({
            "veiculos": Veiculo.objects.all(),
            "filtro_veiculo": self.request.GET.get("veiculo", ""),
            "filtro_paciente": self.request.GET.get("paciente", ""),
        })
        return contexto
