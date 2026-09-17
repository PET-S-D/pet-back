"""
PDF do diretório de unidades (GEO-B7) com a identidade visual do
Matrici@mente. `montar_linhas` isola o conteúdo (facilita o teste);
`gerar_pdf_unidades` monta o documento com reportlab.
"""

from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

NAVY = colors.HexColor("#0d2c6b")
CYAN = colors.HexColor("#00b0f0")
CINZA = colors.HexColor("#64748b")

CABECALHO = ["Nome", "Tipo", "Município/UF", "Endereço", "Telefone", "Situação"]


def montar_linhas(unidades):
    """Estrutura tabular do diretório (usada pelo PDF e pelos testes)."""
    linhas = []
    for u in unidades:
        cidade = "/".join(x for x in (u.municipio, u.uf) if x) or "—"
        linhas.append(
            [
                u.nome,
                u.get_tipo_display(),
                cidade,
                u.endereco or "—",
                u.telefone or "—",
                "Ativa" if u.ativa else "Inativa",
            ]
        )
    return linhas


def gerar_pdf_unidades(unidades):
    """Gera o PDF do diretório e retorna os bytes."""
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=landscape(A4),
        topMargin=1.5 * cm,
        bottomMargin=1.5 * cm,
        leftMargin=1.5 * cm,
        rightMargin=1.5 * cm,
        title="Diretório de Unidades — Matrici@mente",
    )
    estilos = getSampleStyleSheet()
    titulo = ParagraphStyle(
        "TituloDoc",
        parent=estilos["Title"],
        textColor=NAVY,
        fontSize=18,
    )
    subt = ParagraphStyle("Subt", parent=estilos["Normal"], textColor=CINZA, fontSize=9)
    celula = ParagraphStyle("Celula", parent=estilos["Normal"], fontSize=8, leading=10)

    elementos = [
        Paragraph("Diretório de Unidades de Saúde", titulo),
        Paragraph(f"Matrici@mente — {len(unidades)} unidade(s)", subt),
        Spacer(1, 0.6 * cm),
    ]

    dados = [CABECALHO] + [
        [Paragraph(str(c), celula) for c in linha] for linha in montar_linhas(unidades)
    ]
    tabela = Table(
        dados,
        repeatRows=1,
        colWidths=[5 * cm, 3 * cm, 3 * cm, 7 * cm, 3 * cm, 2.5 * cm],
    )
    tabela.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), NAVY),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTSIZE", (0, 0), (-1, 0), 9),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 6),
                ("TOPPADDING", (0, 0), (-1, 0), 6),
                (
                    "ROWBACKGROUNDS",
                    (0, 1),
                    (-1, -1),
                    [colors.white, colors.HexColor("#f7f9fc")],
                ),
                ("LINEBELOW", (0, 0), (-1, 0), 1, CYAN),
                ("GRID", (0, 1), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
    )
    elementos.append(tabela)
    doc.build(elementos)
    return buffer.getvalue()
