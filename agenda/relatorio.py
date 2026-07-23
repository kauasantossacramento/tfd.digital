"""Manifesto de passageiros em PDF (seção "Secretaria: veículos e viagens").

Usa `reportlab` (dependência leve, sem bibliotecas nativas do sistema,
ao contrário do weasyprint) — importante para manter o ambiente simples
de instalar em servidores de prefeituras pequenas.
"""
import io

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet


def gerar_manifesto_pdf(veiculo, data_viagem, viagens, config_institucional):
    """Gera o PDF da lista de passageiros de um veículo numa data. Retorna
    os bytes do arquivo, prontos para uma `HttpResponse`."""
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

    info_veiculo = (
        f"<b>Veículo:</b> {veiculo.placa}"
        + (f" — {veiculo.modelo}" if veiculo.modelo else "")
        + f" &nbsp;&nbsp; <b>Capacidade:</b> {veiculo.capacidade} passageiros<br/>"
        + f"<b>Data:</b> {data_viagem:%d/%m/%Y}"
        + (f" &nbsp;&nbsp; <b>Motorista:</b> {veiculo.motorista_padrao}" if veiculo.motorista_padrao else "")
    )
    elementos.append(Paragraph(info_veiculo, estilos["Normal"]))
    elementos.append(Spacer(1, 0.7 * cm))

    cabecalho = ["Protocolo", "Paciente", "Telefone", "Cartão SUS", "Acompanhante", "Embarque"]
    linhas = [cabecalho]
    for viagem in viagens:
        paciente = viagem.solicitacao.paciente
        acompanhante = viagem.solicitacao.acompanhantes.first()
        linhas.append([
            viagem.solicitacao.protocolo,
            paciente.nome_completo,
            paciente.telefone_contato or "—",
            paciente.cartao_sus or "—",
            acompanhante.nome_completo if acompanhante else "Não",
            f"{viagem.horario_saida:%H:%M} · {viagem.local_embarque}",
        ])

    if len(linhas) == 1:
        linhas.append(["—", "Nenhum passageiro alocado nesta data.", "", "", "", ""])

    tabela = Table(linhas, repeatRows=1, colWidths=[2.4*cm, 4*cm, 2.6*cm, 2.8*cm, 3*cm, 4.2*cm])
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
    elementos.append(Paragraph(
        f"Total de passageiros: {len([l for l in linhas[1:] if l[0] != '—'])}", estilos["Normal"]))

    documento.build(elementos)
    return buffer.getvalue()
