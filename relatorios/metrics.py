"""
Agregadores de métricas para os relatórios gerenciais (S9-01/02).

As funções recebem os `query_params` (filtros: de, ate, unidade, perfil) e
retornam estruturas prontas para o dashboard. Usam `aggregate`/`annotate` para
não trazer casos linha a linha.
"""

from django.contrib.auth import get_user_model
from django.db.models import (
    Avg,
    Count,
    DurationField,
    ExpressionWrapper,
    F,
    OuterRef,
    Q,
    Subquery,
)
from django.db.models.functions import TruncMonth

from casos.models import Caso, CasoHistorico

User = get_user_model()

ESTADOS_ABERTOS = [
    Caso.Estado.ABERTO,
    Caso.Estado.EM_DISCUSSAO,
    Caso.Estado.AGUARDANDO_REUNIAO,
    Caso.Estado.AGUARDANDO_COMPLEMENTO,
]


def _casos_filtrados(params):
    qs = Caso.objects.all()
    de = params.get("de")
    ate = params.get("ate")
    unidade = params.get("unidade")
    perfil = params.get("perfil")
    municipio = params.get("municipio")
    if de:
        qs = qs.filter(created_at__date__gte=de)
    if ate:
        qs = qs.filter(created_at__date__lte=ate)
    if unidade:
        qs = qs.filter(unidade_destino=unidade)
    if perfil:
        qs = qs.filter(criador__perfil=perfil)
    if municipio:
        qs = qs.filter(unidade_destino__municipio__icontains=municipio)
    return qs


def _horas(media):
    return round(media.total_seconds() / 3600, 1) if media else None


def _tempo_medio_encerramento_horas(qs_encerrados):
    """Média (h) entre a criação do caso e o registro de ENCERRADO."""
    encerrado_em = (
        CasoHistorico.objects.filter(
            caso=OuterRef("pk"), estado_novo=Caso.Estado.ENCERRADO
        )
        .order_by("created_at")
        .values("created_at")[:1]
    )
    anotado = qs_encerrados.annotate(encerrado_em=Subquery(encerrado_em)).annotate(
        duracao=ExpressionWrapper(
            F("encerrado_em") - F("created_at"), output_field=DurationField()
        )
    )
    return _horas(anotado.aggregate(m=Avg("duracao"))["m"])


def resumo(params):
    qs = _casos_filtrados(params)
    total = qs.count()

    por_estado = [
        {
            "estado": r["estado"],
            "estado_display": Caso.Estado(r["estado"]).label,
            "total": r["total"],
        }
        for r in qs.values("estado").annotate(total=Count("id")).order_by("estado")
    ]

    por_unidade = [
        {
            "unidade_id": r["unidade_destino"],
            "unidade": r["unidade_destino__nome"],
            "total": r["total"],
        }
        for r in qs.values("unidade_destino", "unidade_destino__nome")
        .annotate(total=Count("id"))
        .order_by("-total")
    ]

    encerrados_qs = qs.filter(estado=Caso.Estado.ENCERRADO)

    return {
        "total": total,
        "abertos": qs.filter(estado__in=ESTADOS_ABERTOS).count(),
        "encerrados": encerrados_qs.count(),
        "recusados": qs.filter(estado=Caso.Estado.RECUSADO).count(),
        "por_estado": por_estado,
        "por_unidade_destino": por_unidade,
        "tempo_medio_encerramento_horas": _tempo_medio_encerramento_horas(
            encerrados_qs
        ),
        "resolutividade": resolutividade(encerrados_qs),
    }


def resolutividade(encerrados_qs):
    """Indicador de resolutividade do matriciamento.

    Entre os casos encerrados, quantos foram resolvidos na própria APS versus
    encaminhados para a especializada. `taxa_aps` é o indicador-chave: quanto
    maior, mais o apoio matricial evitou encaminhamentos.
    """
    por_desfecho = {
        r["desfecho"]: r["total"]
        for r in encerrados_qs.values("desfecho").annotate(total=Count("id"))
    }
    resolvidos = por_desfecho.get(Caso.Desfecho.RESOLVIDO_APS, 0)
    encaminhados = por_desfecho.get(Caso.Desfecho.ENCAMINHADO, 0)
    outro = por_desfecho.get(Caso.Desfecho.OUTRO, 0)
    sem_registro = por_desfecho.get("", 0)
    # Base da taxa: só casos com desfecho clínico definido (APS vs encaminhado).
    base = resolvidos + encaminhados
    taxa_aps = round(100 * resolvidos / base, 1) if base else None
    return {
        "resolvido_aps": resolvidos,
        "encaminhado": encaminhados,
        "outro": outro,
        "sem_registro": sem_registro,
        "taxa_aps": taxa_aps,
    }


def produtividade(params):
    """Casos atendidos e tempo médio de resposta por especialista (S9-02)."""
    qs = _casos_filtrados(params)
    resultado = []
    for esp in User.objects.filter(perfil=User.Perfil.ESPECIALIZADO).select_related(
        "unidade"
    ):
        atendidos = qs.filter(historico__autor=esp).distinct()
        n = atendidos.count()

        primeira_acao = (
            CasoHistorico.objects.filter(caso=OuterRef("pk"), autor=esp)
            .order_by("created_at")
            .values("created_at")[:1]
        )
        anotado = atendidos.annotate(primeira=Subquery(primeira_acao)).annotate(
            resposta=ExpressionWrapper(
                F("primeira") - F("created_at"), output_field=DurationField()
            )
        )
        media = anotado.aggregate(m=Avg("resposta"))["m"]

        resultado.append(
            {
                "especialista_id": esp.id,
                "especialista": esp.get_full_name() or esp.username,
                "unidade": esp.unidade.nome if esp.unidade else None,
                "casos_atendidos": n,
                "tempo_medio_resposta_horas": _horas(media),
            }
        )

    resultado.sort(key=lambda x: x["casos_atendidos"], reverse=True)
    return resultado


def geografico(params):
    """
    Distribuição geográfica da demanda (GEO-B5).

    - `por_municipio`: total e encerrados por município da unidade de destino.
    - `por_unidade`: unidades de destino com coordenadas + total de casos,
      para plotar bolhas no mapa (Leaflet). Unidades sem lat/lng entram só na
      contagem por município.
    """
    qs = _casos_filtrados(params)

    por_municipio = [
        {
            "municipio": r["unidade_destino__municipio"] or "Não informado",
            "total": r["total"],
            "encerrados": r["encerrados"],
        }
        for r in qs.values("unidade_destino__municipio")
        .annotate(
            total=Count("id"),
            encerrados=Count("id", filter=Q(estado=Caso.Estado.ENCERRADO)),
        )
        .order_by("-total")
    ]

    por_unidade = [
        {
            "unidade_id": r["unidade_destino"],
            "nome": r["unidade_destino__nome"],
            "tipo": r["unidade_destino__tipo"],
            "municipio": r["unidade_destino__municipio"],
            "latitude": float(r["unidade_destino__latitude"]),
            "longitude": float(r["unidade_destino__longitude"]),
            "total": r["total"],
        }
        for r in qs.filter(
            unidade_destino__latitude__isnull=False,
            unidade_destino__longitude__isnull=False,
        )
        .values(
            "unidade_destino",
            "unidade_destino__nome",
            "unidade_destino__tipo",
            "unidade_destino__municipio",
            "unidade_destino__latitude",
            "unidade_destino__longitude",
        )
        .annotate(total=Count("id"))
        .order_by("-total")
    ]

    return {"por_municipio": por_municipio, "por_unidade": por_unidade}


def serie_temporal(params):
    """Casos abertos e encerrados por mês (S9-05)."""
    qs = _casos_filtrados(params)
    por_mes = (
        qs.annotate(mes=TruncMonth("created_at"))
        .values("mes")
        .annotate(
            total=Count("id"),
            encerrados=Count("id", filter=Q(estado=Caso.Estado.ENCERRADO)),
        )
        .order_by("mes")
    )
    return [
        {
            "mes": r["mes"].strftime("%Y-%m"),
            "total": r["total"],
            "encerrados": r["encerrados"],
        }
        for r in por_mes
        if r["mes"]
    ]


def carga_unidades(params):
    """
    Carga de trabalho por unidade de destino: matriz unidade x estado com a
    contagem de casos ATIVOS (não encerrados/recusados). Serve de heatmap para
    identificar unidades sobrecarregadas. Mesmos filtros do resumo.

    Retorna:
      - `estados`: colunas do heatmap ({value, label})
      - `unidades`: linhas ({id, nome, por_estado:{...}, total}), ordenadas
        pela carga total (desc)
      - `max_total`: maior carga entre as unidades (escala de cor)
    """
    qs = _casos_filtrados(params).filter(estado__in=ESTADOS_ABERTOS)

    estados = [{"value": e.value, "label": e.label} for e in ESTADOS_ABERTOS]

    linhas = (
        qs.values("unidade_destino", "unidade_destino__nome", "estado")
        .annotate(total=Count("id"))
        .order_by()
    )

    por_unidade = {}
    for r in linhas:
        uid = r["unidade_destino"]
        if uid not in por_unidade:
            por_unidade[uid] = {
                "id": uid,
                "nome": r["unidade_destino__nome"],
                "por_estado": {e.value: 0 for e in ESTADOS_ABERTOS},
                "total": 0,
            }
        por_unidade[uid]["por_estado"][r["estado"]] = r["total"]
        por_unidade[uid]["total"] += r["total"]

    unidades = sorted(
        por_unidade.values(), key=lambda u: (-u["total"], u["nome"] or "")
    )
    max_total = max((u["total"] for u in unidades), default=0)

    return {"estados": estados, "unidades": unidades, "max_total": max_total}
