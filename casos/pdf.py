"""
Geração do PDF de um caso (S8-03) com a identidade visual do Matrici@mente.

`montar_secoes` isola o conteúdo (para validação em teste — S8-07) e
`gerar_pdf_caso` monta o documento com reportlab.
"""

from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

NAVY = colors.HexColor("#0d2c6b")
CYAN = colors.HexColor("#00b0f0")
CINZA = colors.HexColor("#64748b")


def _fmt(dt):
    return dt.strftime("%d/%m/%Y %H:%M") if dt else "—"


def montar_secoes(caso):
    """Estrutura de conteúdo do relatório (usada pelo PDF e pelos testes)."""
    dados = [
        ("Prontuário", caso.prontuario),
        (
            "Origem → Destino",
            f"{getattr(caso.unidade_origem, 'nome', '—')} → "
            f"{getattr(caso.unidade_destino, 'nome', '—')}",
        ),
        ("Criador", caso.criador.get_full_name() if caso.criador else "—"),
        ("Estado atual", caso.get_estado_display()),
        ("Aberto em", _fmt(caso.created_at)),
    ]

    historico = [
        (
            (
                f"{h.get_estado_novo_display()}"
                if not h.estado_anterior
                else f"{caso.Estado(h.estado_anterior).label} → "
                f"{h.get_estado_novo_display()}"
            ),
            (h.autor.get_full_name() if h.autor else "Sistema"),
            _fmt(h.created_at),
            h.motivo or "",
        )
        for h in caso.historico.all()
    ]

    comentarios = [
        (c.autor.get_full_name() if c.autor else "Usuário", c.texto, _fmt(c.created_at))
        for c in caso.comentarios.all()
    ]

    feedback = None
    fb = getattr(caso, "feedback", None)
    if fb:
        feedback = {
            "nota": fb.nota,
            "comentario": fb.comentario,
            "autor": fb.autor.get_full_name() if fb.autor else "—",
        }

    return {
        "titulo": f"Relatório do caso {caso.prontuario}",
        "dados": dados,
        "descricao": caso.descricao,
        "parecer": caso.parecer_final,
        "desfecho": caso.get_desfecho_display() if caso.desfecho else "",
        "devolutiva": {
            "conduta": caso.conduta,
            "plano_acompanhamento": caso.plano_acompanhamento,
            "sinais_alerta": caso.sinais_alerta,
        },
        "historico": historico,
        "comentarios": comentarios,
        "feedback": feedback,
    }


def gerar_pdf_caso(caso) -> bytes:
    secoes = montar_secoes(caso)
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

    story = [
        Paragraph("Matrici@mente", h_marca),
        Paragraph(secoes["titulo"], h_sub),
    ]

    # Dados
    tabela = Table([[k, v] for k, v in secoes["dados"]], colWidths=[5 * cm, 11 * cm])
    tabela.setStyle(
        TableStyle(
            [
                ("TEXTCOLOR", (0, 0), (0, -1), CINZA),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("LINEBELOW", (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
            ]
        )
    )
    story += [Paragraph("Dados do caso", h_sec), tabela]

    story += [Paragraph("Descrição", h_sec), Paragraph(secoes["descricao"], corpo)]

    if secoes["parecer"]:
        story += [
            Paragraph("Parecer final", h_sec),
            Paragraph(secoes["parecer"], corpo),
        ]

    if secoes.get("desfecho"):
        story.append(Paragraph(f"<b>Desfecho:</b> {secoes['desfecho']}", corpo))

    dev = secoes.get("devolutiva") or {}
    if any(dev.values()):
        story.append(Paragraph("Devolutiva à APS", h_sec))
        rotulos = [
            ("conduta", "Conduta proposta"),
            ("plano_acompanhamento", "Plano de acompanhamento"),
            ("sinais_alerta", "Sinais de alerta"),
        ]
        for chave, rotulo in rotulos:
            if dev.get(chave):
                story.append(Paragraph(f"<b>{rotulo}:</b> {dev[chave]}", corpo))
                story.append(Spacer(1, 4))

    story.append(Paragraph("Linha do tempo", h_sec))
    if secoes["historico"]:
        for titulo, autor, quando, motivo in secoes["historico"]:
            txt = f"<b>{titulo}</b> — {autor} · {quando}"
            if motivo:
                txt += f"<br/><i>Motivo: {motivo}</i>"
            story.append(Paragraph(txt, corpo))
            story.append(Spacer(1, 4))
    else:
        story.append(Paragraph("Sem eventos.", corpo))

    story.append(Paragraph("Comentários", h_sec))
    if secoes["comentarios"]:
        for autor, texto, quando in secoes["comentarios"]:
            story.append(Paragraph(f"<b>{autor}</b> ({quando}): {texto}", corpo))
            story.append(Spacer(1, 4))
    else:
        story.append(Paragraph("Sem comentários.", corpo))

    if secoes["feedback"]:
        fb = secoes["feedback"]
        story += [
            Paragraph("Avaliação da APS", h_sec),
            Paragraph(
                f"Nota: <b>{fb['nota']}/5</b> — {fb['autor']}"
                + (f"<br/>{fb['comentario']}" if fb["comentario"] else ""),
                corpo,
            ),
        ]

    doc.build(story)
    return buffer.getvalue()
