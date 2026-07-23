"""Gera o PDF institucional/comercial do TFD.Digital (material da KS TEC
para apresentar o sistema a gestores públicos).

Este script é independente do projeto Django — usa só `reportlab`
(já uma dependência do projeto para os relatórios internos) e os
arquivos desta mesma pasta (`comercial/`). Não importa `django`, não lê
`settings`, não toca no banco de dados.

Uso:
    python comercial/gerar_pdf_institucional.py
Gera `comercial/TFD-Digital-Apresentacao-Comercial.pdf`.
"""
import os

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import (
    HRFlowable,
    Image,
    KeepTogether,
    NextPageTemplate,
    PageBreak,
    PageTemplate,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
from reportlab.platypus.frames import Frame

PASTA = os.path.dirname(os.path.abspath(__file__))
LOGO = os.path.join(PASTA, "assets", "ks-tec-logo.png")
SAIDA = os.path.join(PASTA, "TFD-Digital-Apresentacao-Comercial.pdf")

# Paleta — mesma da página comercial (azul da marca KS TEC, verde de
# saúde/produto, amarelo de destaque).
AZUL_MARCA = colors.HexColor("#0016E1")
AZUL_PROFUNDO = colors.HexColor("#0A1442")
VERDE_SAUDE = colors.HexColor("#0F8A4B")
AMARELO_SINAL = colors.HexColor("#E3A600")
AMARELO_SUAVE = colors.HexColor("#FBF0D6")
VERDE_SUAVE = colors.HexColor("#E4F4EA")
TINTA = colors.HexColor("#0B1220")
TINTA_SUAVE = colors.HexColor("#4A5170")
BORDA = colors.HexColor("#D8DCEE")

LARGURA, ALTURA = A4
MARGEM = 1.8 * cm


def _cabecalho_rodape(canvas, documento):
    canvas.saveState()

    # Rodapé: logo pequeno + CNPJ + página
    canvas.drawImage(
        LOGO, MARGEM, 1.0 * cm, width=2.6 * cm, height=2.6 * cm * (394 / 1284),
        preserveAspectRatio=True, mask="auto",
    )
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(TINTA_SUAVE)
    canvas.drawString(
        MARGEM + 3.1 * cm, 1.35 * cm,
        "KS TEC Soluções de Tecnologia Ltda · CNPJ 62.501.281/0001-13 · kstec.online",
    )
    canvas.drawRightString(LARGURA - MARGEM, 1.35 * cm, f"Página {documento.page}")

    canvas.setStrokeColor(BORDA)
    canvas.setLineWidth(0.6)
    canvas.line(MARGEM, 1.85 * cm, LARGURA - MARGEM, 1.85 * cm)
    canvas.restoreState()


def _estilos():
    return {
        "titulo": ParagraphStyle(
            "titulo", fontName="Times-Bold", fontSize=30, leading=34,
            textColor=AZUL_PROFUNDO, spaceAfter=4,
        ),
        "subtitulo": ParagraphStyle(
            "subtitulo", fontName="Helvetica", fontSize=12.5, leading=17,
            textColor=TINTA_SUAVE, spaceAfter=14,
        ),
        "rotulo_secao": ParagraphStyle(
            "rotulo_secao", fontName="Helvetica-Bold", fontSize=9, leading=11,
            textColor=VERDE_SAUDE, spaceAfter=4,
        ),
        "h2": ParagraphStyle(
            "h2", fontName="Times-Bold", fontSize=16, leading=19,
            textColor=AZUL_PROFUNDO, spaceBefore=1, spaceAfter=7,
        ),
        "corpo": ParagraphStyle(
            "corpo", fontName="Helvetica", fontSize=10, leading=15,
            textColor=TINTA, spaceAfter=8,
        ),
        "corpo_suave": ParagraphStyle(
            "corpo_suave", fontName="Helvetica", fontSize=9.3, leading=13.5,
            textColor=TINTA_SUAVE, spaceAfter=6,
        ),
        "item_titulo": ParagraphStyle(
            "item_titulo", fontName="Helvetica-Bold", fontSize=10.2, leading=13,
            textColor=TINTA, spaceAfter=2,
        ),
        "item_corpo": ParagraphStyle(
            "item_corpo", fontName="Helvetica", fontSize=9, leading=12.5,
            textColor=TINTA_SUAVE,
        ),
        "ref_legal": ParagraphStyle(
            "ref_legal", fontName="Courier-Bold", fontSize=8.3, leading=11,
            textColor=AZUL_MARCA, spaceAfter=4,
        ),
        "aviso": ParagraphStyle(
            "aviso", fontName="Helvetica", fontSize=8.6, leading=12.5,
            textColor=TINTA,
        ),
        "corpo_claro": ParagraphStyle(
            "corpo_claro", fontName="Helvetica", fontSize=10.5, leading=15.5,
            textColor=colors.white,
        ),
    }


def _recurso(estilos, titulo, corpo):
    return [Paragraph(titulo, estilos["item_titulo"]), Paragraph(corpo, estilos["item_corpo"])]


def construir():
    estilos = _estilos()
    documento = SimpleDocTemplate(
        SAIDA, pagesize=A4,
        topMargin=3.1 * cm, bottomMargin=2.3 * cm,
        leftMargin=MARGEM, rightMargin=MARGEM,
        title="TFD.Digital — Apresentação Comercial",
        author="KS TEC Soluções de Tecnologia",
    )
    frame = Frame(MARGEM, 2.3 * cm, LARGURA - 2 * MARGEM, ALTURA - 3.1 * cm - 2.3 * cm, id="corpo")
    documento.addPageTemplates([
        PageTemplate(id="padrao", frames=[frame], onPage=_cabecalho_rodape),
    ])

    elementos = []

    # ---------------- Cabeçalho da página 1 ----------------
    logo_img = Image(LOGO, width=4.6 * cm, height=4.6 * cm * (394 / 1284))
    elementos.append(logo_img)
    elementos.append(Spacer(1, 0.5 * cm))
    elementos.append(Paragraph("TFD.Digital", estilos["titulo"]))
    elementos.append(Paragraph(
        "Sistema white-label de gestão do Tratamento Fora de Domicílio (TFD) para "
        "Secretarias Municipais de Saúde — do pedido do cidadão ao agendamento da viagem, "
        "num único sistema com identidade visual da sua prefeitura.",
        estilos["subtitulo"],
    ))
    elementos.append(HRFlowable(width="100%", thickness=2, color=AMARELO_SINAL, spaceAfter=16))

    # ---------------- O que é ----------------
    elementos.append(Paragraph("O QUE É", estilos["rotulo_secao"]))
    elementos.append(Paragraph("Menos telefone e papel. Mais controle sobre cada viagem.", estilos["h2"]))
    elementos.append(Paragraph(
        "O TFD é uma obrigação do SUS sempre que o município não tem, localmente, a "
        "especialidade ou o procedimento que o paciente precisa. Sem um sistema, esse "
        "processo costuma virar pasta de papel, planilha de controle de vagas por veículo "
        "e ligações para confirmar cada viagem. O TFD.Digital organiza tudo isso num fluxo "
        "digital único: cadastro e solicitação pelo celular, triagem e decisão pela equipe "
        "da Secretaria, agendamento de frota com vagas calculadas automaticamente, e "
        "acompanhamento do status em tempo real pelo próprio cidadão.",
        estilos["corpo"],
    ))
    elementos.append(Spacer(1, 0.3 * cm))

    # ---------------- Características ----------------
    elementos.append(Paragraph("CARACTERÍSTICAS", estilos["rotulo_secao"]))
    elementos.append(Paragraph("Um sistema completo, não um formulário online", estilos["h2"]))

    recursos = [
        ("Cadastro e solicitação por etapas",
         "Wizard mobile-first em linguagem simples, pensado para um público com pouca "
         "familiaridade digital."),
        ("Agendamento inteligente de frota",
         "Vagas calculadas pela capacidade do veículo; motoristas atribuídos por viagem; "
         "viagens recorrentes para tratamentos semanais."),
        ("Itinerário e manifesto em PDF",
         "Ponto de partida, paradas e previsão de retorno, com manifesto de passageiros "
         "pronto para imprimir."),
        ("Assistente de IA com leitura por voz",
         "Chat que responde dúvidas de uso, com microfone e leitura em voz alta — nunca "
         "opina sobre o mérito de um caso."),
        ("Aplicativo instalável (PWA)",
         "O cidadão instala no celular como um app comum, sem loja de aplicativos."),
        ("Identidade visual da prefeitura",
         "Cores, brasão, logo e textos ajustados por painel, sem deploy nem código."),
        ("Dados sensíveis cifrados",
         "CPF, CNS e RG cifrados em repouso; sessão expira por inatividade; acesso a "
         "laudo é auditado."),
        ("Relatórios gerenciais",
         "Viagens e solicitações por período, em PDF, prontos para reunião de gestão."),
        ("Integração com o e-SUS APS",
         "Arquitetura pronta para envio automático de registros, com histórico de "
         "tentativas e reenvio automático."),
    ]
    linhas = []
    for i in range(0, len(recursos), 3):
        trio = recursos[i:i + 3]
        celulas = [_recurso(estilos, t, c) for t, c in trio]
        while len(celulas) < 3:
            celulas.append([Paragraph("", estilos["item_corpo"])])
        linhas.append(celulas)
    tabela_recursos = Table(linhas, colWidths=[(LARGURA - 2 * MARGEM) / 3.0] * 3)
    tabela_recursos.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 14),
    ]))
    elementos.append(tabela_recursos)

    elementos.append(NextPageTemplate("padrao"))
    elementos.append(PageBreak())

    # ---------------- Benefícios para a gestão ----------------
    elementos.append(Paragraph("PARA A GESTÃO E O GESTOR", estilos["rotulo_secao"]))
    elementos.append(Paragraph("O que muda na cadeira do gestor", estilos["h2"]))

    beneficios = [
        ("Visão gerencial em tempo real",
         "KPIs de solicitações, cadastros e viagens do mês num único painel."),
        ("Menos risco jurídico",
         "Toda aprovação/negativa fica registrada com autor e motivo — reduz exposição "
         "em auditorias."),
        ("Menos retrabalho",
         "Sem planilha paralela de controle de vagas — o sistema calcula sozinho."),
        ("Atendimento mais rápido ao cidadão",
         "Menos telefonema e ida presencial só para saber status."),
        ("Dados protegidos por padrão",
         "Servidor exclusivo por prefeitura — nenhum outro município tem acesso."),
        ("Decisão baseada em relatório",
         "Exporte viagens e solicitações do período em PDF, prontos para reunião."),
    ]
    linhas_beneficios = []
    for i in range(0, len(beneficios), 2):
        par = beneficios[i:i + 2]
        celulas = [_recurso(estilos, t, c) for t, c in par]
        while len(celulas) < 2:
            celulas.append([Paragraph("", estilos["item_corpo"])])
        linhas_beneficios.append(celulas)
    tabela_beneficios = Table(linhas_beneficios, colWidths=[(LARGURA - 2 * MARGEM) / 2.0] * 2)
    tabela_beneficios.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 14),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 14),
    ]))
    elementos.append(tabela_beneficios)
    elementos.append(Spacer(1, 0.05 * cm))

    # ---------------- Fundamentação legal ----------------
    elementos.append(Paragraph("FUNDAMENTAÇÃO LEGAL", estilos["rotulo_secao"]))
    elementos.append(Paragraph("Por que isso não é só tecnologia", estilos["h2"]))

    legal = [
        ("CF/88, ART. 196 · LEI 8.080/1990", "Garantia de acesso à saúde",
         "O TFD é uma obrigação do SUS quando o município não tem a especialidade "
         "necessária — o sistema organiza esse fluxo com rastreabilidade de cada etapa."),
        ("LEI 13.709/2018 — LGPD", "Proteção de dados por padrão",
         "Consentimento, criptografia de CPF/CNS/RG, auditoria de acesso a dado sensível "
         "e rotina de exportação/anonimização já vêm prontas."),
        ("LEI 13.146/2015 · WCAG 2.1 AA", "Acessibilidade e transparência",
         "Contraste adequado, navegação por teclado e leitura por voz — para o público "
         "real do TFD: majoritariamente idoso."),
    ]
    for ref, titulo, corpo in legal:
        elementos.append(KeepTogether([
            Paragraph(ref, estilos["ref_legal"]),
            Paragraph(titulo, estilos["item_titulo"]),
            Paragraph(corpo, estilos["corpo_suave"]),
        ]))

    tabela_aviso = Table(
        [[Paragraph(
            "<b>Aviso:</b> as referências acima situam o contexto legal do TFD e da "
            "proteção de dados; não constituem parecer jurídico. A caracterização final "
            "de qualquer contratação deve ser sempre validada pela assessoria jurídica e "
            "pelo setor de licitações do município.",
            estilos["aviso"],
        )]],
        colWidths=[LARGURA - 2 * MARGEM],
    )
    tabela_aviso.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), AMARELO_SUAVE),
        ("BOX", (0, 0), (-1, -1), 0.6, AMARELO_SINAL),
        ("LEFTPADDING", (0, 0), (-1, -1), 12),
        ("RIGHTPADDING", (0, 0), (-1, -1), 12),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
    ]))
    elementos.append(Spacer(1, 0.1 * cm))
    elementos.append(tabela_aviso)
    elementos.append(PageBreak())

    # ---------------- Formas de contratação ----------------
    elementos.append(Paragraph("FORMAS DE CONTRATAÇÃO", estilos["rotulo_secao"]))
    elementos.append(Paragraph("Caminhos possíveis, dentro da Lei 14.133/2021", estilos["h2"]))

    contratacao = [
        ("ART. 75 — DISPENSA DE LICITAÇÃO", "Contratação direta por valor ou natureza do objeto",
         "Aplicável quando o valor estimado se enquadra nos limites da lei, ou quando a "
         "natureza do objeto justifica a dispensa do processo licitatório completo."),
        ("ART. 74 — INEXIGIBILIDADE DE LICITAÇÃO", "Quando não há viabilidade de competição",
         "Aplicável quando o objeto tem características técnicas específicas — como um "
         "sistema desenvolvido e mantido exclusivamente pela KS TEC — que tornam inviável "
         "a competição entre fornecedores."),
    ]
    linhas_contratacao = []
    for ref, titulo, corpo in contratacao:
        linhas_contratacao.append([[
            Paragraph(ref, estilos["ref_legal"]),
            Paragraph(titulo, estilos["item_titulo"]),
            Paragraph(corpo, estilos["item_corpo"]),
        ]])
    tabela_contratacao = Table(
        [[c[0] for c in linhas_contratacao]],
        colWidths=[(LARGURA - 2 * MARGEM) / 2.0 - 0.3 * cm] * 2,
    )
    tabela_contratacao.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("BOX", (0, 0), (0, 0), 0.6, BORDA),
        ("BOX", (1, 0), (1, 0), 0.6, BORDA),
        ("LEFTPADDING", (0, 0), (-1, -1), 12),
        ("RIGHTPADDING", (0, 0), (-1, -1), 12),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
    ]))
    elementos.append(tabela_contratacao)
    elementos.append(Spacer(1, 0.6 * cm))

    # ---------------- Demonstração ----------------
    tabela_demo = Table(
        [[Paragraph(
            "<b>Quer ver o TFD.Digital rodando de verdade?</b><br/>"
            "Link da demonstração: <i>a ser inserido pela equipe comercial da KS TEC</i>.<br/>"
            "Contato: kstec.online",
            estilos["corpo_claro"],
        )]],
        colWidths=[LARGURA - 2 * MARGEM],
    )
    tabela_demo.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), AZUL_PROFUNDO),
        ("LEFTPADDING", (0, 0), (-1, -1), 16),
        ("RIGHTPADDING", (0, 0), (-1, -1), 16),
        ("TOPPADDING", (0, 0), (-1, -1), 14),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 14),
    ]))
    elementos.append(tabela_demo)

    documento.build(elementos)
    return SAIDA


if __name__ == "__main__":
    caminho = construir()
    print(f"PDF gerado em: {caminho}")
