# -*- coding: utf-8 -*-
"""
Deixa o sistema usando apenas as unidades reais do piloto Benedito Bentes:

- Cria os serviços de referência como unidades ESPECIALIZADAS de destino
  (CAPS, UPA, hospitais) — as 6 USFs seguem como origem (APS).
- Apaga os casos demo (e suas reuniões/anexos/comentários em cascata) e as
  unidades demo que sobraram.
- Religa os usuários de teste a unidades válidas.
- Recria alguns casos de exemplo com unidades válidas (origem USF ->
  destino especializado), com estados e datas variados, e reuniões.

    docker compose run --rm backend python manage.py shell < scripts/reset_unidades_casos.py
"""

from datetime import timedelta

from django.utils import timezone

from accounts.models import Territorio, Unidade, User
from agendamento.models import Reuniao
from casos.models import Caso

AGORA = timezone.now()

territorio = Territorio.objects.filter(nome="Benedito Bentes").first()

# ── 1) Destinos especializados (serviços de referência) ──────────────────
DESTINOS = [
    ("CAPS Noraci Pedrosa", Unidade.Tipo.CAPS),
    ("UPA Benedito Bentes", Unidade.Tipo.AMBULATORIO),
    ("Hospital Portugal Ramalho", Unidade.Tipo.AMBULATORIO),
    ("Hospital Ib Gatto", Unidade.Tipo.AMBULATORIO),
    ("Hamilton Falcão", Unidade.Tipo.AMBULATORIO),
]
dest = {}
for nome, tipo in DESTINOS:
    u, criada = Unidade.objects.get_or_create(
        nome=nome,
        defaults={"tipo": tipo, "municipio": "Maceió", "uf": "AL", "ativa": True},
    )
    dest[nome] = u
    print(f"destino: {nome} ({'criado' if criada else 'ok'})")

usfs = list(
    Unidade.objects.filter(tipo=Unidade.Tipo.APS, nome__startswith="USF").order_by(
        "nome"
    )
)
nomes_validos = {u.nome for u in usfs} | set(dest)

# ── 2) Religa usuários de teste a unidades válidas ───────────────────────
usf_carla = next((u for u in usfs if "Carla" in u.nome), usfs[0] if usfs else None)
aps = User.objects.filter(email="aps@test.com").first()
esp = User.objects.filter(email="esp@test.com").first()
if aps and usf_carla:
    aps.unidade = usf_carla
    aps.save(update_fields=["unidade"])
if esp:
    esp.unidade = dest["CAPS Noraci Pedrosa"]
    esp.save(update_fields=["unidade"])

# ── 3) Apaga casos demo (cascata) e unidades fora da lista válida ────────
n_casos = Caso.objects.count()
Caso.objects.all().delete()
print(f"casos demo apagados: {n_casos}")

removidas = []
for u in Unidade.objects.exclude(nome__in=nomes_validos):
    removidas.append(u.nome)
    u.delete()
print("unidades removidas:", removidas or "nenhuma")


# ── 4) Recria casos de exemplo com unidades válidas ──────────────────────
def novo_caso(pront, descricao, destino, estado, dias_atras, parecer=""):
    caso = Caso(
        prontuario=pront,
        descricao=descricao,
        unidade_origem=usf_carla,
        unidade_destino=destino,
        criador=aps,
    )
    caso._autor = aps
    caso.save()  # ABERTO + histórico
    if estado != Caso.Estado.ABERTO:
        caso._autor = esp if destino == esp.unidade else aps
        caso.estado = estado
        if parecer:
            caso.parecer_final = parecer
        caso.save()
    quando = AGORA - timedelta(days=dias_atras)
    Caso.objects.filter(id=caso.id).update(created_at=quando, updated_at=quando)
    return caso


caps = dest["CAPS Noraci Pedrosa"]
exemplos = [
    (
        "MAT-0001",
        "Adolescente com sintomas de ansiedade e automutilação.",
        caps,
        Caso.Estado.EM_DISCUSSAO,
        5,
    ),
    (
        "MAT-0002",
        "Paciente com uso abusivo de álcool; apoio do CAPS.",
        caps,
        Caso.Estado.ABERTO,
        2,
    ),
    (
        "MAT-0003",
        "Gestante de alto risco para avaliação de urgência.",
        dest["UPA Benedito Bentes"],
        Caso.Estado.AGUARDANDO_REUNIAO,
        9,
    ),
    (
        "MAT-0004",
        "Idoso com crise hipertensiva recorrente.",
        dest["Hospital Portugal Ramalho"],
        Caso.Estado.ABERTO,
        1,
    ),
    (
        "MAT-0005",
        "Transtorno depressivo encerrado com plano de cuidado.",
        caps,
        Caso.Estado.ENCERRADO,
        20,
        "Plano de cuidado compartilhado definido.",
    ),
    (
        "MAT-0006",
        "Criança com necessidade de avaliação especializada.",
        dest["Hospital Ib Gatto"],
        Caso.Estado.AGUARDANDO_COMPLEMENTO,
        14,
    ),
]
casos = {}
for args in exemplos:
    c = novo_caso(*args)
    casos[args[0]] = c
    print(f"caso: {c.prontuario} -> {c.unidade_destino.nome} [{c.estado}]")

# ── 5) Reuniões desta semana (casos do CAPS, com aps + esp) ──────────────
base = timezone.localtime(AGORA).replace(minute=0, second=0, microsecond=0)


def reuniao(caso, dt, dur, mod):
    r = Reuniao.objects.create(
        caso=caso, data_hora=dt, duracao_minutos=dur, modalidade=mod, criado_por=aps
    )
    r.participantes.add(aps, esp)
    return r


reuniao(casos["MAT-0001"], base.replace(hour=14), 30, "ONLINE")
reuniao(
    casos["MAT-0002"], (base + timedelta(days=1)).replace(hour=10), 45, "PRESENCIAL"
)
reuniao(casos["MAT-0005"], (base + timedelta(days=3)).replace(hour=9), 30, "ONLINE")

print("Reset concluído. Unidades agora:")
for u in Unidade.objects.all().order_by("tipo", "nome"):
    print(f"  {u.tipo} | {u.nome}")
