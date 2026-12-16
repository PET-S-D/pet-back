"""
Relatório executivo de indicadores em PDF (S9-06).

Agrega os mesmos indicadores da tela de Relatórios (resumo, resolutividade,
carga por unidade, série temporal e produtividade) em um único documento para
entregar/apresentar. `montar_secoes_executivo` isola o conteúdo (testável) e
`gerar_pdf_executivo` monta o PDF com reportlab, reaproveitando a identidade
visual do PDF de caso.
"""

from datetime import datetime, timezone
from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from . import metrics

NAVY = colors.HexColor("#0d2c6b")
CINZA = colors.HexColor("#64748b")
LINHA = colors.HexColor("#e2e8f0")


def _pct(v):
    return f"{v}%" if v is not None else "—"


def _num(v):
    return "—" if v is None else str(v)


def montar_secoes_executivo(params):
    """Estrutura de conteúdo do relatório executivo (usada pelo PDF e testes)."""
    resumo = metrics.resumo(params)
    res = resumo.get("resolutividade", {})
    temporal = metrics.serie_temporal(params)
    carga = metrics.carga_unidades(params)
    produt = metrics.produtividade(params)

    visao_geral = [
        ("Total de casos", _num(resumo.get("total"))),
        ("Em aberto", _num(resumo.get("abertos"))),
        ("Encerrados", _num(resumo.get("encerrados"))),
        ("Recusados", _num(resumo.get("recusados"))),
        (
            "Tempo médio de encerramento (h)",
            _num(resumo.get("tempo_medio_encerramento_horas")),
        ),
    ]

    resolutividade = [
        ("Taxa de resolução na APS", _pct(res.get("taxa_aps"))),
        ("Resolvidos na APS", _num(res.get("resolvido_aps"))),
        ("Encaminhados para a especializada", _num(res.get("encaminhado"))),
        ("Outro desfecho", _num(res.get("outro"))),
        ("Sem desfecho registrado", _num(res.get("sem_registro"))),
    ]

    por_estado = [
        (e["estado_display"], str(e["total"])) for e in resumo.get("por_estado", [])
    ]

    carga_unidades = [
        (u["nome"] or "—", str(u["total"])) for u in carga.get("unidades", [])
    ]

    serie = [(r["mes"], str(r["total"]), str(r["encerrados"])) for r in temporal]

    produtividade = [
        (
            p["especialista"],
            str(p["casos_atendidos"]),
            _num(p["tempo_medio_resposta_horas"]),
        )
        for p in produt
        if p["casos_atendidos"] > 0
    ]

    return {
        "titulo": "Relatório executivo de indicadores",
        "gerado_em": datetime.now(timezone.utc).astimezone(),
        "visao_geral": visao_geral,
        "resolutividade": resolutividade,
        "por_estado": por_estado,
        "carga_unidades": carga_unidades,
        "serie": serie,
        "produtividade": produtividade,
    }


def _tabela_kv(dados):
    tabela = Table([[k, v] for k, v in dados], colWidths=[9 * cm, 7 * cm])
    tabela.setStyle(
        TableStyle(
            [
                ("TEXTCOLOR", (0, 0), (0, -1), CINZA),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("LINEBELOW", (0, 0), (-1, -1), 0.5, LINHA),
            ]
        )
    )
    return tabela


def _tabela_cols(cabecalho, linhas):
    data = [cabecalho] + linhas
    larguras = [16 * cm / len(cabecalho)] * len(cabecalho)
    tabela = Table(data, colWidths=larguras)
    tabela.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), NAVY),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("LINEBELOW", (0, 1), (-1, -1), 0.5, LINHA),
                (
                    "ROWBACKGROUNDS",
                    (0, 1),
                    (-1, -1),
                    [colors.white, colors.HexColor("#f8fafc")],
                ),
            ]
        )
    )
    return tabela


def gerar_pdf_executivo(params) -> bytes:
    secoes = montar_secoes_executivo(params)
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        topMargin=2 * cm,
        bottomMargin=2 * cm,
        leftMargin=2 * cm,
        rightMargin=2 * cm,
        title=secoes["titulo"],
    )

    base = getSampleStyleSheet()
    h_marca = ParagraphStyle(
        "marca", parent=base["Title"], textColor=NAVY, fontSize=20, spaceAfter=2
    )
    h_sub = ParagraphStyle(
        "sub", parent=base["Normal"], textColor=CINZA, fontSize=10, spaceAfter=14
    )
    h_sec = ParagraphStyle(
        "sec",
        parent=base["Heading2"],
        textColor=NAVY,
        fontSize=13,
        spaceBefore=14,
        spaceAfter=6,
    )
    corpo = ParagraphStyle(
        "corpo", parent=base["Normal"], fontSize=10, alignment=TA_LEFT, leading=14
    )

    gerado = secoes["gerado_em"].strftime("%d/%m/%Y %H:%M")
    story = [
        Paragraph("Matrici@mente", h_marca),
        Paragraph(f"{secoes['titulo']} — gerado em {gerado}", h_sub),
        Paragraph("Visão geral", h_sec),
        _tabela_kv(secoes["visao_geral"]),
        Paragraph("Resolutividade do matriciamento", h_sec),
        _tabela_kv(secoes["resolutividade"]),
        Paragraph(
            "A taxa de resolução na APS considera apenas casos encerrados com "
            "desfecho clínico definido (resolvido × encaminhado). Quanto maior, "
            "mais o apoio matricial evitou encaminhamentos.",
            corpo,
        ),
    ]

    story.append(Paragraph("Casos por estado", h_sec))
    if secoes["por_estado"]:
        story.append(_tabela_cols(["Estado", "Casos"], secoes["por_estado"]))
    else:
        story.append(Paragraph("Sem casos no período.", corpo))

    story.append(Paragraph("Carga por unidade (casos ativos)", h_sec))
    if secoes["carga_unidades"]:
        story.append(_tabela_cols(["Unidade", "Ativos"], secoes["carga_unidades"]))
    else:
        story.append(Paragraph("Sem casos ativos no período.", corpo))

    story.append(Paragraph("Evolução mensal", h_sec))
    if secoes["serie"]:
        story.append(_tabela_cols(["Mês", "Abertos", "Encerrados"], secoes["serie"]))
    else:
        story.append(Paragraph("Sem dados no período.", corpo))

    story.append(Paragraph("Produtividade por especialista", h_sec))
    if secoes["produtividade"]:
        story.append(
            _tabela_cols(
                ["Especialista", "Casos", "Resp. média (h)"],
                secoes["produtividade"],
            )
        )
    else:
        story.append(Paragraph("Sem atuação de especialistas no período.", corpo))

    story.append(Spacer(1, 16))
    story.append(
        Paragraph(
            "Documento gerado automaticamente pela plataforma Matrici@mente. "
            "Não contém dados pessoais identificáveis de pacientes.",
            h_sub,
        )
    )

    doc.build(story)
    return buffer.getvalue()
