"""
Sugestão de horários de reunião a partir da disponibilidade autodeclarada.

Combina os blocos de disponibilidade (accounts.Disponibilidade) dos
participantes do caso com as reuniões já existentes para:
  - sugerir os próximos horários em que todos os participantes que declararam
    disponibilidade estão livres (`sugerir_slots`);
  - apontar quem ficaria fora da própria disponibilidade em um horário dado,
    para a negociação entre as equipes (`fora_disponibilidade`).
"""

from datetime import datetime, timedelta

from django.utils import timezone

from accounts.models import Disponibilidade
from .models import Reuniao
from .serializers import participantes_do_caso


def _blocos_por_usuario(usuarios_ids):
    """dict usuario_id -> lista de (dia_semana, hora_inicio, hora_fim)."""
    mapa = {uid: [] for uid in usuarios_ids}
    for d in Disponibilidade.objects.filter(usuario_id__in=usuarios_ids):
        mapa[d.usuario_id].append((d.dia_semana, d.hora_inicio, d.hora_fim))
    return mapa


def _intersecao_do_dia(blocos_por_user, ids, dia_semana):
    """Interseção das faixas livres de todos os `ids` naquele dia (lista de (ini, fim))."""
    faixas = None
    for uid in ids:
        do_dia = [
            (ini, fim) for (dow, ini, fim) in blocos_por_user[uid] if dow == dia_semana
        ]
        if not do_dia:
            return []  # alguém não tem faixa nesse dia -> sem interseção
        if faixas is None:
            faixas = do_dia
            continue
        nova = []
        for a_ini, a_fim in faixas:
            for b_ini, b_fim in do_dia:
                ini = max(a_ini, b_ini)
                fim = min(a_fim, b_fim)
                if ini < fim:
                    nova.append((ini, fim))
        faixas = nova
        if not faixas:
            return []
    return faixas or []


def _merge_intervalos(intervalos):
    """Une faixas (ini, fim) sobrepostas/adjacentes de um mesmo dia."""
    if not intervalos:
        return []
    ordenados = sorted(intervalos)
    saida = [ordenados[0]]
    for ini, fim in ordenados[1:]:
        ult_ini, ult_fim = saida[-1]
        if ini <= ult_fim:
            saida[-1] = (ult_ini, max(ult_fim, fim))
        else:
            saida.append((ini, fim))
    return saida


def _minutos(t_ini, t_fim):
    return (t_fim.hour * 60 + t_fim.minute) - (t_ini.hour * 60 + t_ini.minute)


def overlap_disponibilidade(ids_a, ids_b):
    """
    Mede a sobreposição de disponibilidade entre dois grupos de usuários.

    Retorna (n_blocos, minutos): quantas faixas em comum e o total de minutos
    em que ALGUÉM de A e ALGUÉM de B estão livres ao mesmo tempo (por dia da
    semana). Serve para rankear unidades por horário em comum com quem abre o
    caso.
    """
    ids_a = list(ids_a)
    ids_b = list(ids_b)
    if not ids_a or not ids_b:
        return (0, 0)
    blocos = _blocos_por_usuario(ids_a + ids_b)
    n_blocos = 0
    minutos = 0
    for dia in range(7):
        a = _merge_intervalos(
            [(i, f) for uid in ids_a for (d, i, f) in blocos[uid] if d == dia]
        )
        b = _merge_intervalos(
            [(i, f) for uid in ids_b for (d, i, f) in blocos[uid] if d == dia]
        )
        for a_ini, a_fim in a:
            for b_ini, b_fim in b:
                ini = max(a_ini, b_ini)
                fim = min(a_fim, b_fim)
                if ini < fim:
                    n_blocos += 1
                    minutos += _minutos(ini, fim)
    return (n_blocos, minutos)


def _tem_conflito(participantes_ids, inicio, fim):
    """True se algum participante já tem reunião sobrepondo [inicio, fim)."""
    candidatas = Reuniao.objects.filter(
        participantes__in=participantes_ids, data_hora__lt=fim
    ).distinct()
    return any(r.fim > inicio for r in candidatas)


def sugerir_slots(caso, duracao_min, dias=14, max_slots=6, passo_min=30):
    """
    Lista de datetimes (aware) em que todos os participantes que declararam
    disponibilidade estão livres e sem conflito de reunião, nos próximos `dias`.
    """
    participantes = list(participantes_do_caso(caso).values_list("id", flat=True))
    if not participantes:
        return []
    blocos = _blocos_por_usuario(participantes)
    declarantes = [uid for uid in participantes if blocos[uid]]
    if not declarantes:
        return []  # ninguém declarou disponibilidade -> nada a sugerir

    tz = timezone.get_current_timezone()
    agora = timezone.localtime()
    slots = []
    for delta in range(1, dias + 1):
        dia = (agora + timedelta(days=delta)).date()
        faixas = _intersecao_do_dia(blocos, declarantes, dia.weekday())
        for ini, fim_faixa in faixas:
            inicio = timezone.make_aware(datetime.combine(dia, ini), tz)
            limite = timezone.make_aware(datetime.combine(dia, fim_faixa), tz)
            while inicio + timedelta(minutes=duracao_min) <= limite:
                fim = inicio + timedelta(minutes=duracao_min)
                if not _tem_conflito(participantes, inicio, fim):
                    slots.append(inicio)
                inicio += timedelta(minutes=passo_min)
        if len(slots) >= max_slots:
            break
    slots.sort()
    return slots[:max_slots]


def fora_disponibilidade(caso, inicio, duracao_min):
    """
    Nomes dos participantes que, no horário dado, ficariam fora da própria
    disponibilidade declarada (para sugerir negociação). Quem não declarou
    disponibilidade não é apontado (desconhecido).
    """
    participantes = list(participantes_do_caso(caso))
    ids = [p.id for p in participantes]
    blocos = _blocos_por_usuario(ids)
    fim = inicio + timedelta(minutes=duracao_min)
    dow = timezone.localtime(inicio).weekday()
    hi, hf = timezone.localtime(inicio).time(), timezone.localtime(fim).time()

    nomes = []
    for p in participantes:
        do_dia = [(ini, f) for (d, ini, f) in blocos[p.id] if d == dow]
        if not do_dia:
            continue  # não declarou -> não aponta
        cabe = any(ini <= hi and hf <= f for (ini, f) in do_dia)
        if not cabe:
            nomes.append(p.get_full_name() or p.username)
    return nomes
