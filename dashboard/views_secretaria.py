import calendar
import datetime
import json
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
from agenda.models import (
    Itinerario,
    Motorista,
    PassageiroViagem,
    RecorrenciaTransporte,
    SerieViagemRecorrente,
    Veiculo,
    ViagemProgramada,
)
from agenda.relatorio import gerar_manifesto_pdf
from auditoria.models import LogAcesso
from core.mixins import RoleRequiredMixin
from core.validators import validar_cpf
from pacientes.models import Paciente
from solicitacoes import services
from solicitacoes.models import DocumentoAnexo, Especialidade, SolicitacaoTFD
from tenant_config.forms import ConfiguracaoInstitucionalForm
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

STATUS_PENDENTES = (
    SolicitacaoTFD.Status.AGUARDANDO_ANALISE,
    SolicitacaoTFD.Status.EM_ANALISE,
    SolicitacaoTFD.Status.DOCUMENTACAO_PENDENTE,
)


class SecretariaDashboardView(RoleRequiredMixin, View):
    """Painel central da Secretaria (KPIs + widgets de navegação) — ponto
    de entrada após o login de ATENDENTE/AUDITOR/GESTOR."""

    perfis_permitidos = PERFIS_SECRETARIA
    template_name = "dashboard/secretaria_dashboard.html"

    def get(self, request):
        hoje = timezone.localdate()
        inicio_mes = hoje.replace(day=1)

        kpi_pendentes = SolicitacaoTFD.objects.filter(status__in=STATUS_PENDENTES).count()
        kpi_solicitacoes_mes = SolicitacaoTFD.objects.filter(
            data_criacao__date__gte=inicio_mes).count()
        kpi_cadastros = Paciente.objects.filter(cadastro_completo=True).count()
        kpi_viagens_mes = ViagemProgramada.objects.filter(
            data__year=hoje.year, data__month=hoje.month).count()

        pode_editar_capa = request.user.tipo_perfil == "GESTOR" or request.user.is_superuser
        form_capa = ConfiguracaoInstitucionalForm(
            instance=ConfiguracaoInstitucional.obter(), somente_capa=True,
        ) if pode_editar_capa else None

        return render(request, self.template_name, {
            "kpi_pendentes": kpi_pendentes,
            "kpi_solicitacoes_mes": kpi_solicitacoes_mes,
            "kpi_cadastros": kpi_cadastros,
            "kpi_viagens_mes": kpi_viagens_mes,
            "pode_editar_capa": pode_editar_capa,
            "form_capa": form_capa,
            "hoje": hoje,
            "primeiro_dia_mes": inicio_mes,
        })


class PendentesAnaliseView(RoleRequiredMixin, View):
    """Lista compacta das solicitações pendentes, com um modal de
    triagem rápida por linha (acessível a partir do KPI do dashboard).
    O modal é só para visão rápida — aprovar/negar continuam exigindo a
    tela de análise completa, com todos os controles."""

    perfis_permitidos = PERFIS_SECRETARIA
    template_name = "dashboard/secretaria_pendentes.html"

    def get(self, request):
        solicitacoes = (
            SolicitacaoTFD.objects.filter(status__in=STATUS_PENDENTES)
            .select_related("paciente", "especialidade")
            .order_by("data_criacao")
        )
        agora = timezone.now()
        pendentes = [
            {
                "pk": solicitacao.pk,
                "protocolo": solicitacao.protocolo,
                "paciente": solicitacao.paciente.nome_completo,
                "telefone": solicitacao.paciente.telefone_contato or "—",
                "especialidade": str(solicitacao.especialidade) if solicitacao.especialidade else "—",
                "status": solicitacao.status_amigavel,
                "dias_em_fila": (agora - solicitacao.data_criacao).days,
                "tem_laudo": hasattr(solicitacao, "laudo"),
                "url_analise": f"/secretaria/solicitacao/{solicitacao.pk}/",
            }
            for solicitacao in solicitacoes
        ]
        return render(request, self.template_name, {
            "pendentes": pendentes,
            "pendentes_json": json.dumps(pendentes),
        })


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
        documentos = solicitacao.documentos.all()
        if documentos.filter(tipo_documento=DocumentoAnexo.Tipo.EXAME).exists():
            LogAcesso.objects.create(
                usuario=request.user, solicitacao=solicitacao,
                recurso="EXAME", detalhe=f"Análise do pedido {solicitacao.protocolo}",
            )
        return render(request, self.template_name, {
            "solicitacao": solicitacao,
            "laudo": laudo,
            "documentos": documentos,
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
        return render(request, self.template_name, self._contexto(request))

    def _contexto(self, request, valores=None, passo_inicial=1):
        itinerarios = Itinerario.objects.filter(ativo=True)
        itinerarios_dados = {
            it.pk: {"partida": it.ponto_partida_padrao, "paradas": it.paradas_padrao}
            for it in itinerarios
        }
        return {
            "veiculos": Veiculo.objects.filter(ativo=True),
            "motoristas": Motorista.objects.filter(ativo=True),
            "itinerarios": itinerarios,
            "itinerarios_json": json.dumps(itinerarios_dados),
            "data_sugerida": request.GET.get("data", ""),
            "valores": valores or {},
            "passo_inicial": passo_inicial,
        }

    def post(self, request):
        posto = request.POST
        erros = []
        passo_erro = None

        def marcar_erro(mensagem, passo):
            nonlocal passo_erro
            erros.append(mensagem)
            if passo_erro is None:
                passo_erro = passo

        veiculo = None
        placa = ""
        modelo_veiculo = ""
        capacidade_veiculo = 4
        if posto.get("veiculo") == "novo":
            placa = (posto.get("novo_veiculo_placa") or "").strip().upper()
            modelo_veiculo = (posto.get("novo_veiculo_modelo") or "").strip()
            if not placa:
                marcar_erro("Informe a placa do novo veículo.", 1)
            elif Veiculo.objects.filter(placa=placa).exists():
                marcar_erro(f"Já existe um veículo cadastrado com a placa {placa}.", 1)
            try:
                capacidade_veiculo = int(posto.get("novo_veiculo_capacidade") or 4)
                if capacidade_veiculo < 1:
                    raise ValueError
            except ValueError:
                marcar_erro("Informe uma capacidade válida para o veículo (número maior que zero).", 1)
        else:
            veiculo = Veiculo.objects.filter(pk=posto.get("veiculo")).first()
            if not veiculo:
                marcar_erro("Selecione um veículo válido.", 1)

        motorista = None
        nome_motorista = ""
        if posto.get("motorista") == "novo":
            nome_motorista = (posto.get("novo_motorista_nome") or "").strip()
            if not nome_motorista:
                marcar_erro("Informe o nome do novo motorista.", 2)
        else:
            motorista = Motorista.objects.filter(pk=posto.get("motorista")).first()
            if not motorista:
                marcar_erro("Selecione um motorista válido.", 2)

        local_embarque = (posto.get("local_embarque") or "").strip()
        if not local_embarque:
            marcar_erro("Informe o ponto de partida da viagem.", 3)

        data_viagem = _parse_data(posto.get("data"))
        if not data_viagem:
            marcar_erro("Informe uma data válida.", 4)

        horario_saida = None
        try:
            horario_saida = datetime.time.fromisoformat(posto.get("horario_saida") or "")
        except ValueError:
            marcar_erro("Informe um horário de saída válido.", 4)

        previsao_retorno = None
        if posto.get("previsao_retorno"):
            try:
                previsao_retorno = datetime.time.fromisoformat(posto["previsao_retorno"])
            except ValueError:
                marcar_erro("Informe uma previsão de retorno válida.", 4)

        if erros:
            for mensagem in erros:
                messages.error(request, mensagem)
            valores = {
                "veiculo": posto.get("veiculo") or "",
                "novo_veiculo_placa": placa,
                "novo_veiculo_modelo": modelo_veiculo,
                "novo_veiculo_capacidade": posto.get("novo_veiculo_capacidade") or "4",
                "motorista": posto.get("motorista") or "",
                "novo_motorista_nome": nome_motorista,
                "novo_motorista_telefone": posto.get("novo_motorista_telefone") or "",
                "itinerario": posto.get("itinerario") or "",
                "local_embarque": local_embarque,
                "paradas": posto.get("paradas") or "",
                "data": posto.get("data") or "",
                "horario_saida": posto.get("horario_saida") or "",
                "previsao_retorno": posto.get("previsao_retorno") or "",
            }
            return render(
                request, self.template_name,
                self._contexto(request, valores=valores, passo_inicial=passo_erro or 1),
            )

        if veiculo is None:
            veiculo = Veiculo.objects.create(placa=placa, modelo=modelo_veiculo, capacidade=capacidade_veiculo)
        if motorista is None:
            motorista = Motorista.objects.create(
                nome=nome_motorista, telefone=(posto.get("novo_motorista_telefone") or "").strip())

        viagem = ViagemProgramada.objects.create(
            veiculo=veiculo, motorista=motorista, data=data_viagem,
            horario_saida=horario_saida,
            local_embarque=local_embarque,
            itinerario_id=posto.get("itinerario") or None,
            paradas=(posto.get("paradas") or "").strip(),
            previsao_retorno=previsao_retorno,
            criado_por=request.user,
        )
        messages.success(request, "Viagem criada! Agora adicione os passageiros.")
        return redirect("secretaria_detalhe_viagem", pk=viagem.pk)


class DetalheViagemProgramadaView(RoleRequiredMixin, View):
    perfis_permitidos = PERFIS_SECRETARIA
    template_name = "dashboard/secretaria_detalhe_viagem.html"

    def get(self, request, pk):
        viagem = get_object_or_404(
            ViagemProgramada.objects.select_related("veiculo", "motorista", "itinerario", "serie"), pk=pk)
        solicitacoes_disponiveis = SolicitacaoTFD.objects.filter(
            status=SolicitacaoTFD.Status.APROVADO, passageiro_viagem__isnull=True,
        ).select_related("paciente")
        return render(request, self.template_name, {
            "viagem": viagem,
            "passageiros": viagem.passageiros.all(),
            "solicitacoes_disponiveis": solicitacoes_disponiveis,
            "veiculos": Veiculo.objects.filter(ativo=True),
            "motoristas": Motorista.objects.filter(ativo=True),
            "itinerarios": Itinerario.objects.filter(ativo=True),
        })


class EditarViagemProgramadaView(RoleRequiredMixin, View):
    """Edita uma ocorrência (dados + itinerário). Se ela pertence a uma
    série, marca `personalizada` — protege de uma propagação futura."""

    perfis_permitidos = PERFIS_SECRETARIA

    def post(self, request, pk):
        viagem = get_object_or_404(ViagemProgramada, pk=pk)
        try:
            horario_saida = datetime.time.fromisoformat(request.POST.get("horario_saida") or "07:00")
        except ValueError:
            messages.error(request, "Informe um horário válido.")
            return redirect("secretaria_detalhe_viagem", pk=pk)

        previsao_retorno = None
        if request.POST.get("previsao_retorno"):
            try:
                previsao_retorno = datetime.time.fromisoformat(request.POST["previsao_retorno"])
            except ValueError:
                pass

        itinerario_id = request.POST.get("itinerario")
        dados = {
            "veiculo": get_object_or_404(Veiculo, pk=request.POST.get("veiculo")),
            "motorista": get_object_or_404(Motorista, pk=request.POST.get("motorista")),
            "horario_saida": horario_saida,
            "local_embarque": (request.POST.get("local_embarque") or "").strip(),
            "itinerario": Itinerario.objects.filter(pk=itinerario_id).first() if itinerario_id else None,
            "paradas": (request.POST.get("paradas") or "").strip(),
            "previsao_retorno": previsao_retorno,
        }
        agenda_services.editar_viagem(viagem, dados)
        messages.success(request, "Viagem atualizada. Os passageiros já cadastrados foram avisados.")
        return redirect("secretaria_detalhe_viagem", pk=pk)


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


class RelatorioSecretariaView(RoleRequiredMixin, View):
    """Widget "Relatórios" do painel — gera um PDF gerencial por período,
    escolhido no modal (viagens ou solicitações). Datas fora do padrão
    ISO ou fora de ordem caem no padrão (mês corrente), nunca erro 500."""

    perfis_permitidos = PERFIS_SECRETARIA

    def get(self, request):
        hoje = timezone.localdate()
        primeiro_dia_mes = hoje.replace(day=1)
        data_inicio = _parse_data(request.GET.get("inicio")) or primeiro_dia_mes
        data_fim = _parse_data(request.GET.get("fim")) or hoje
        if data_fim < data_inicio:
            data_inicio, data_fim = data_fim, data_inicio

        config = ConfiguracaoInstitucional.obter()
        tipo = request.GET.get("tipo")
        if tipo == "solicitacoes":
            from solicitacoes.relatorio import gerar_relatorio_solicitacoes_periodo
            pdf_bytes = gerar_relatorio_solicitacoes_periodo(data_inicio, data_fim, config)
            nome_arquivo = f"relatorio-solicitacoes-{data_inicio:%Y-%m-%d}-a-{data_fim:%Y-%m-%d}.pdf"
        else:
            from agenda.relatorio import gerar_relatorio_viagens_periodo
            pdf_bytes = gerar_relatorio_viagens_periodo(data_inicio, data_fim, config)
            nome_arquivo = f"relatorio-viagens-{data_inicio:%Y-%m-%d}-a-{data_fim:%Y-%m-%d}.pdf"

        resposta = HttpResponse(pdf_bytes, content_type="application/pdf")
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


class ItinerariosView(RoleRequiredMixin, View):
    """Cadastro de itinerários nomeados e reaproveitáveis."""

    perfis_permitidos = PERFIS_SECRETARIA
    template_name = "dashboard/secretaria_itinerarios.html"

    def get(self, request):
        return render(request, self.template_name, {"itinerarios": Itinerario.objects.all()})

    def post(self, request):
        nome = (request.POST.get("nome") or "").strip()
        if not nome:
            messages.error(request, "Dê um nome ao itinerário.")
            return redirect("secretaria_itinerarios")
        Itinerario.objects.create(
            nome=nome,
            ponto_partida_padrao=(request.POST.get("ponto_partida_padrao") or "").strip(),
            paradas_padrao=(request.POST.get("paradas_padrao") or "").strip(),
        )
        messages.success(request, f"Itinerário \"{nome}\" cadastrado.")
        return redirect("secretaria_itinerarios")


class SeriesRecorrentesView(RoleRequiredMixin, View):
    """Lista + criação de séries de viagem recorrente."""

    perfis_permitidos = PERFIS_SECRETARIA
    template_name = "dashboard/secretaria_series.html"

    def get(self, request):
        return render(request, self.template_name, {
            "series": SerieViagemRecorrente.objects.select_related("veiculo", "motorista"),
            "veiculos": Veiculo.objects.filter(ativo=True),
            "motoristas": Motorista.objects.filter(ativo=True),
            "itinerarios": Itinerario.objects.filter(ativo=True),
            "dias_semana": SerieViagemRecorrente.DiaSemana.choices,
        })

    def post(self, request):
        nome = (request.POST.get("nome") or "").strip()
        if not nome:
            messages.error(request, "Dê um nome à série.")
            return redirect("secretaria_series")
        try:
            horario_saida = datetime.time.fromisoformat(request.POST.get("horario_saida") or "07:00")
        except ValueError:
            messages.error(request, "Informe um horário de saída válido.")
            return redirect("secretaria_series")
        previsao_retorno = None
        if request.POST.get("previsao_retorno"):
            try:
                previsao_retorno = datetime.time.fromisoformat(request.POST["previsao_retorno"])
            except ValueError:
                pass
        data_inicio = _parse_data(request.POST.get("data_inicio")) or timezone.localdate()
        data_fim = _parse_data(request.POST.get("data_fim"))
        itinerario_id = request.POST.get("itinerario")

        serie = SerieViagemRecorrente.objects.create(
            nome=nome,
            itinerario_id=itinerario_id or None,
            veiculo=get_object_or_404(Veiculo, pk=request.POST.get("veiculo")),
            motorista=get_object_or_404(Motorista, pk=request.POST.get("motorista")),
            dia_semana=request.POST.get("dia_semana"),
            horario_saida=horario_saida,
            local_embarque=(request.POST.get("local_embarque") or "").strip(),
            previsao_retorno=previsao_retorno,
            data_inicio=data_inicio,
            data_fim=data_fim,
            criado_por=request.user,
        )
        agenda_services.gerar_ocorrencias_recorrentes()
        messages.success(request, f"Série \"{nome}\" criada e primeiras viagens geradas.")
        return redirect("secretaria_detalhe_serie", pk=serie.pk)


class DetalheSerieRecorrenteView(RoleRequiredMixin, View):
    """Detalhe da série: dados, pacientes recorrentes e ação de propagar
    as mudanças para as ocorrências futuras não personalizadas."""

    perfis_permitidos = PERFIS_SECRETARIA
    template_name = "dashboard/secretaria_detalhe_serie.html"

    def get(self, request, pk):
        serie = get_object_or_404(SerieViagemRecorrente, pk=pk)
        return render(request, self.template_name, {
            "serie": serie,
            "recorrencias": serie.pacientes_recorrentes.select_related("paciente"),
            "proximas_ocorrencias": serie.ocorrencias.filter(
                data__gte=timezone.localdate()).order_by("data")[:12],
            "veiculos": Veiculo.objects.filter(ativo=True),
            "motoristas": Motorista.objects.filter(ativo=True),
            "itinerarios": Itinerario.objects.filter(ativo=True),
        })

    def post(self, request, pk):
        """Atualiza os dados-padrão da série (não mexe em ocorrências já geradas)."""
        serie = get_object_or_404(SerieViagemRecorrente, pk=pk)
        serie.veiculo = get_object_or_404(Veiculo, pk=request.POST.get("veiculo"))
        serie.motorista = get_object_or_404(Motorista, pk=request.POST.get("motorista"))
        try:
            serie.horario_saida = datetime.time.fromisoformat(request.POST.get("horario_saida") or "07:00")
        except ValueError:
            messages.error(request, "Horário inválido.")
            return redirect("secretaria_detalhe_serie", pk=pk)
        serie.local_embarque = (request.POST.get("local_embarque") or "").strip()
        itinerario_id = request.POST.get("itinerario")
        serie.itinerario_id = itinerario_id or None
        serie.ativo = bool(request.POST.get("ativo"))
        serie.save()
        messages.success(
            request,
            "Série atualizada. As mudanças valem para as próximas viagens ainda não geradas — "
            "use \"Aplicar às futuras\" para atualizar também as já criadas.",
        )
        return redirect("secretaria_detalhe_serie", pk=pk)


class AplicarSerieFuturasView(RoleRequiredMixin, View):
    perfis_permitidos = PERFIS_SECRETARIA

    def post(self, request, pk):
        serie = get_object_or_404(SerieViagemRecorrente, pk=pk)
        total = agenda_services.aplicar_serie_as_futuras(serie)
        messages.success(
            request,
            f"{total} viagem(ns) futura(s) atualizada(s). Viagens já personalizadas individualmente não foram alteradas.",
        )
        return redirect("secretaria_detalhe_serie", pk=pk)


class AdicionarRecorrenciaView(RoleRequiredMixin, View):
    """Vincula um paciente (por CPF) à série — passa a ser adicionado
    automaticamente em toda ocorrência futura gerada dessa série."""

    perfis_permitidos = PERFIS_SECRETARIA

    def post(self, request, pk):
        from core.encrypted_fields import hash_cpf
        from pacientes.models import Paciente

        serie = get_object_or_404(SerieViagemRecorrente, pk=pk)
        cpf = re.sub(r"\D", "", request.POST.get("cpf") or "")
        paciente = Paciente.objects.filter(cpf_hash=hash_cpf(cpf)).first()
        if not paciente:
            messages.error(request, "Nenhum paciente cadastrado com esse CPF.")
            return redirect("secretaria_detalhe_serie", pk=pk)
        _, criado = RecorrenciaTransporte.objects.get_or_create(
            paciente=paciente, serie=serie, defaults={"criado_por": request.user},
        )
        if criado:
            messages.success(request, f"{paciente.nome_completo} agora viaja recorrentemente nesta série.")
        else:
            messages.info(request, f"{paciente.nome_completo} já estava na recorrência desta série.")
        return redirect("secretaria_detalhe_serie", pk=pk)


class RemoverRecorrenciaView(RoleRequiredMixin, View):
    perfis_permitidos = PERFIS_SECRETARIA

    def post(self, request, pk, recorrencia_id):
        recorrencia = get_object_or_404(RecorrenciaTransporte, pk=recorrencia_id, serie_id=pk)
        recorrencia.delete()
        messages.success(request, "Recorrência removida.")
        return redirect("secretaria_detalhe_serie", pk=pk)
