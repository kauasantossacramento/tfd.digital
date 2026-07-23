"""Relatório gerencial de solicitações de TFD por período (widget
"Relatórios" do painel da Secretaria). Mesmo padrão de `agenda/relatorio.py`
— reportlab, sem dependências nativas de sistema."""
import io

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from .models import SolicitacaoTFD


def gerar_relatorio_solicitacoes_periodo(data_inicio, data_fim, config_institucional):
    buffer = io.BytesIO()
    documento = SimpleDocTemplate(
        buffer, pagesize=A4,
        topMargin=1.5 * cm, bottomMargin=1.5 * cm,
        leftMargin=1.5 * cm, rightMargin=1.5 * cm,
    )
    estilos = getSampleStyleSheet()
    elementos = []

    elementos.append(Paragraph(
        f"{config_institucional.nome_programa} — Relatório de Solicitações", estilos["Title"]))
    elementos.append(Paragraph(
        f"Prefeitura de {config_institucional.nome_municipio} — Secretaria Municipal de Saúde",
        estilos["Normal"]))
    elementos.append(Paragraph(
        f"Período: {data_inicio:%d/%m/%Y} a {data_fim:%d/%m/%Y}", estilos["Normal"]))
    elementos.append(Spacer(1, 0.6 * cm))

    solicitacoes = SolicitacaoTFD.objects.filter(
        data_criacao__date__gte=data_inicio, data_criacao__date__lte=data_fim,
    ).exclude(status=SolicitacaoTFD.Status.RASCUNHO).select_related(
        "paciente", "especialidade",
    ).order_by("data_criacao")

    resumo_por_status = {}
    for solicitacao in solicitacoes:
        resumo_por_status[solicitacao.get_status_display()] = (
            resumo_por_status.get(solicitacao.get_status_display(), 0) + 1)
    if resumo_por_status:
        texto_resumo = " &nbsp;·&nbsp; ".join(
            f"<b>{quantidade}</b> {rotulo}" for rotulo, quantidade in resumo_por_status.items())
        elementos.append(Paragraph(texto_resumo, estilos["Normal"]))
        elementos.append(Spacer(1, 0.4 * cm))

    cabecalho = ["Protocolo", "Paciente", "Especialidade", "Status", "Criada em"]
    linhas = [cabecalho]
    for solicitacao in solicitacoes:
        linhas.append([
            solicitacao.protocolo or "—",
            solicitacao.paciente.nome_completo,
            solicitacao.especialidade.nome if solicitacao.especialidade_id else "—",
            solicitacao.get_status_display(),
            f"{solicitacao.data_criacao:%d/%m/%Y}",
        ])
    if len(linhas) == 1:
        linhas.append(["Nenhuma solicitação enviada neste período.", "", "", "", ""])

    tabela = Table(linhas, repeatRows=1, colWidths=[3*cm, 5*cm, 3.5*cm, 3.5*cm, 2.5*cm])
    tabela.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(config_institucional.cor_primaria)),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CCCCCC")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F5F6F7")]),
    ]))
    elementos.append(tabela)
    elementos.append(Spacer(1, 0.8 * cm))
    elementos.append(Paragraph(
        f"Total de solicitações no período: {solicitacoes.count()}", estilos["Normal"]))

    documento.build(elementos)
    return buffer.getvalue()
