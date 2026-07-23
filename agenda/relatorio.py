"""Manifesto de passageiros em PDF (seção "Secretaria: veículos e viagens").

Usa `reportlab` (dependência leve, sem bibliotecas nativas do sistema,
ao contrário do weasyprint) — importante para manter o ambiente simples
de instalar em servidores de prefeituras pequenas.
"""
import io

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def gerar_manifesto_pdf(viagem_programada, config_institucional):
    """Gera o PDF da lista de passageiros de uma `ViagemProgramada`.
    Retorna os bytes do arquivo, prontos para uma `HttpResponse`."""
    buffer = io.BytesIO()
    documento = SimpleDocTemplate(
        buffer, pagesize=A4,
        topMargin=1.5 * cm, bottomMargin=1.5 * cm,
        leftMargin=1.5 * cm, rightMargin=1.5 * cm,
    )
    estilos = getSampleStyleSheet()
    elementos = []

    elementos.append(Paragraph(
        f"{config_institucional.nome_programa} — Manifesto de Viagem", estilos["Title"]))
    elementos.append(Paragraph(
        f"Prefeitura de {config_institucional.nome_municipio} — Secretaria Municipal de Saúde",
        estilos["Normal"]))
    elementos.append(Spacer(1, 0.5 * cm))

    veiculo = viagem_programada.veiculo
    info_veiculo = (
        f"<b>Veículo:</b> {veiculo.placa}"
        + (f" — {veiculo.modelo}" if veiculo.modelo else "")
        + f" &nbsp;&nbsp; <b>Capacidade:</b> {veiculo.capacidade} passageiros<br/>"
        + f"<b>Data:</b> {viagem_programada.data:%d/%m/%Y}"
        + f" &nbsp;&nbsp; <b>Horário:</b> {viagem_programada.horario_saida:%H:%M}"
        + f" &nbsp;&nbsp; <b>Motorista:</b> {viagem_programada.motorista.nome}<br/>"
        + f"<b>Local de embarque:</b> {viagem_programada.local_embarque}"
    )
    elementos.append(Paragraph(info_veiculo, estilos["Normal"]))
    elementos.append(Spacer(1, 0.5 * cm))

    linhas_itinerario = [f"<b>Itinerário{f' — {viagem_programada.itinerario.nome}' if viagem_programada.itinerario else ''}:</b>"]
    linhas_itinerario.append(f"Partida: {viagem_programada.local_embarque} às {viagem_programada.horario_saida:%H:%M}")
    paradas = viagem_programada.lista_paradas
    if paradas:
        linhas_itinerario.append("Paradas: " + " → ".join(paradas))
    if viagem_programada.previsao_retorno:
        linhas_itinerario.append(f"Previsão de retorno: {viagem_programada.previsao_retorno:%H:%M}")
    elementos.append(Paragraph("<br/>".join(linhas_itinerario), estilos["Normal"]))
    elementos.append(Spacer(1, 0.7 * cm))

    cabecalho = ["Passageiro", "CPF", "Telefone", "Protocolo", "Origem"]
    linhas = [cabecalho]
    for passageiro in viagem_programada.passageiros.select_related(
        "solicitacao__paciente", "paciente",
    ):
        linhas.append([
            passageiro.nome_exibicao,
            passageiro.cpf_exibicao or "—",
            passageiro.telefone_exibicao or "—",
            passageiro.solicitacao.protocolo if passageiro.solicitacao_id else "—",
            "TFD" if passageiro.solicitacao_id else "Cadastro manual",
        ])

    if len(linhas) == 1:
        linhas.append(["Nenhum passageiro alocado nesta viagem.", "", "", "", ""])

    tabela = Table(linhas, repeatRows=1, colWidths=[4.5*cm, 3*cm, 3*cm, 3*cm, 3.5*cm])
    tabela.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(config_institucional.cor_primaria)),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CCCCCC")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F5F6F7")]),
    ]))
    elementos.append(tabela)
    elementos.append(Spacer(1, 1 * cm))
    total_passageiros = viagem_programada.passageiros.count()
    elementos.append(Paragraph(
        f"Total de passageiros: {total_passageiros} / {viagem_programada.veiculo.capacidade} vagas",
        estilos["Normal"],
    ))

    documento.build(elementos)
    return buffer.getvalue()


def gerar_relatorio_viagens_periodo(data_inicio, data_fim, config_institucional):
    """Relatório gerencial (widget "Relatórios" do painel da Secretaria):
    todas as viagens programadas num período, com veículo, motorista,
    status e ocupação — para acompanhamento da gestão, não é o manifesto
    de uma viagem específica (ver `gerar_manifesto_pdf`)."""
    from .models import ViagemProgramada

    buffer = io.BytesIO()
    documento = SimpleDocTemplate(
        buffer, pagesize=A4,
        topMargin=1.5 * cm, bottomMargin=1.5 * cm,
        leftMargin=1.5 * cm, rightMargin=1.5 * cm,
    )
    estilos = getSampleStyleSheet()
    elementos = []

    elementos.append(Paragraph(
        f"{config_institucional.nome_programa} — Relatório de Viagens", estilos["Title"]))
    elementos.append(Paragraph(
        f"Prefeitura de {config_institucional.nome_municipio} — Secretaria Municipal de Saúde",
        estilos["Normal"]))
    elementos.append(Paragraph(
        f"Período: {data_inicio:%d/%m/%Y} a {data_fim:%d/%m/%Y}", estilos["Normal"]))
    elementos.append(Spacer(1, 0.6 * cm))

    viagens = ViagemProgramada.objects.filter(
        data__gte=data_inicio, data__lte=data_fim,
    ).select_related("veiculo", "motorista").order_by("data", "horario_saida")

    cabecalho = ["Data", "Saída", "Veículo", "Motorista", "Status", "Ocupação"]
    linhas = [cabecalho]
    for viagem in viagens:
        linhas.append([
            f"{viagem.data:%d/%m/%Y}",
            f"{viagem.horario_saida:%H:%M}",
            viagem.veiculo.placa,
            viagem.motorista.nome,
            viagem.get_status_display(),
            f"{viagem.vagas_ocupadas}/{viagem.veiculo.capacidade}",
        ])
    if len(linhas) == 1:
        linhas.append(["Nenhuma viagem programada neste período.", "", "", "", "", ""])

    tabela = Table(linhas, repeatRows=1, colWidths=[2.4*cm, 2*cm, 3*cm, 4.5*cm, 3*cm, 2.6*cm])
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
    total_realizadas = viagens.filter(status=ViagemProgramada.Status.REALIZADA).count()
    elementos.append(Paragraph(
        f"Total de viagens no período: {viagens.count()} "
        f"(realizadas: {total_realizadas})", estilos["Normal"],
    ))

    documento.build(elementos)
    return buffer.getvalue()
