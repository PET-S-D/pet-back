"""
Exportação de relatórios em CSV (streaming) e XLSX (S9-03).

O CSV usa `StreamingHttpResponse` para aguentar grandes volumes sem carregar
tudo em memória. O XLSX usa o modo write-only do openpyxl.
"""

import csv
from io import BytesIO

from django.http import HttpResponse, StreamingHttpResponse
from openpyxl import Workbook

CABECALHO = [
    "ID",
    "Prontuário",
    "Estado",
    "Unidade de origem",
    "Unidade de destino",
    "Criador",
    "Aberto em",
]


def _linhas(qs):
    """Gera as linhas do relatório de casos (iterável, sem materializar tudo)."""
    yield CABECALHO
    for caso in qs.select_related(
        "unidade_origem", "unidade_destino", "criador"
    ).iterator():
        yield [
            caso.id,
            caso.prontuario,
            caso.get_estado_display(),
            caso.unidade_origem.nome if caso.unidade_origem else "",
            caso.unidade_destino.nome if caso.unidade_destino else "",
            caso.criador.get_full_name() if caso.criador else "",
            caso.created_at.strftime("%d/%m/%Y %H:%M"),
        ]


class _Echo:
    """Buffer que apenas devolve o que recebe (para o csv.writer em streaming)."""

    def write(self, value):
        return value


def exportar_csv(qs):
    writer = csv.writer(_Echo())

    def _stream():
        # BOM UTF-8: Excel (pt-BR) lê acentos corretamente.
        yield "﻿"
        for linha in _linhas(qs):
            yield writer.writerow(linha)

    resposta = StreamingHttpResponse(
        _stream(),
        content_type="text/csv; charset=utf-8",
    )
    resposta["Content-Disposition"] = 'attachment; filename="relatorio-casos.csv"'
    return resposta


def exportar_xlsx(qs):
    wb = Workbook(write_only=True)
    ws = wb.create_sheet(title="Casos")
    for linha in _linhas(qs):
        ws.append(linha)
    buffer = BytesIO()
    wb.save(buffer)
    buffer.seek(0)
    resposta = HttpResponse(
        buffer.getvalue(),
        content_type=(
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        ),
    )
    resposta["Content-Disposition"] = 'attachment; filename="relatorio-casos.xlsx"'
    return resposta
