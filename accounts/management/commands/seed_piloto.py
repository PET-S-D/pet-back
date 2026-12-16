# -*- coding: utf-8 -*-
"""
Popula o ambiente com os dados do piloto Benedito Bentes e contas de teste.

Pensado para produção sem shell (Render free): roda no deploy quando a env
`SEED_PILOTO` é verdadeira. Idempotente — pode rodar a cada deploy.

Cria:
  - 1 conta por perfil (APS, ESPECIALIZADO, GESTOR, ADMIN), senha em
    SEED_TEST_PASSWORD (default "Matriciamente@2026").
  - Território "Benedito Bentes" + 6 USFs (origem/APS) com área e mapa.
  - 5 destinos especializados (serviços de referência).
  - Casos e reuniões de exemplo.

Observação: no tier gratuito o media é efêmero; os mapas são re-anexados a
cada execução do seed.
"""

import os
from datetime import timedelta

from django.core.files import File
from django.core.management.base import BaseCommand
from django.utils import timezone

from accounts.models import Territorio, Unidade, User
from agendamento.models import Reuniao
from casos.models import Caso

MAPS_DIR = "/app/scripts/seed_cobertura_maps"

SERVICOS_REFERENCIA = """Serviços de referência do território Benedito Bentes:

Urgência e emergência
- UPA Benedito Bentes

Saúde mental
- CAPS Noraci Pedrosa

Hospitais de referência
- Hospital Portugal Ramalho
- Hospital Ib Gatto
- Hamilton Falcão

Assistência social
- CREAS Benedito Bentes
- CRAS Cidade Sorriso
- CRAS Selma Bandeira

Proteção da criança e do adolescente
- Conselho Tutelar IX

Atenção especializada
- Unidade de Saúde da Gente / FAN
"""

USFS = [
    (
        "USF Aliomar Lins",
        "aliomar_lins.webp",
        "Equipamentos sociais no território:\n- Ponto 6 (temporário)\n"
        "- Instituição de matriz africana",
    ),
    (
        "USF CAIC Benedito Bentes",
        "caic.webp",
        "Equipamentos sociais no território:\n- Casa de Atividades Novo Horizonte\n"
        "- CEPEC\n- Igreja Assembleia de Deus",
    ),
    (
        "USF Carla Nogueira",
        "carla_nogueira.webp",
        "Equipamentos sociais no território:\n- Escola Estadual Dr. Francisco Mello\n"
        "- Instituto Agiliza\n- Escola de Ensino Fundamental Selma Bandeira\n"
        "- Associação dos Moradores do Selma Bandeira\n- AFAEAL\n"
        "- Associação de Moradores do Paulo Bandeira\n"
        "- Escola Municipal Dra. Elizabeth Anne Lyra Lopes de Farias",
    ),
    (
        "USF Dídimo Otto",
        "didimo_otto.webp",
        "Equipamentos sociais no território:\n- Projeto Jalom e Simone\n"
        "- Igreja evangélica\n- Instituto Renascer",
    ),
    (
        "USF Frei Damião",
        "frei_damiao.webp",
        "Equipamentos sociais no território:\n- CEU das Artes\n- Instituto Pereira\n"
        "- Escola Municipal Frei Damião\n- Instituto IFC\n"
        "- Instituto de Desenvolvimento e Proteção Social (Instituto Acudir)",
    ),
    (
        "USF Robson Cavalcante",
        "robson_cavalcante.webp",
        "Equipamentos sociais no território:\n- Campo Society\n"
        "- Cadastro Único Benedito Bentes\n- Arena esportiva Sorriso II\n"
        "- Associação Cidade Sorriso II\n- Instituto Mizpah",
    ),
]

DESTINOS = [
    ("CAPS Noraci Pedrosa", Unidade.Tipo.CAPS),
    ("UPA Benedito Bentes", Unidade.Tipo.AMBULATORIO),
    ("Hospital Portugal Ramalho", Unidade.Tipo.AMBULATORIO),
    ("Hospital Ib Gatto", Unidade.Tipo.AMBULATORIO),
    ("Hamilton Falcão", Unidade.Tipo.AMBULATORIO),
]

# Coordenadas aproximadas (bairro Benedito Bentes e serviços de referência em
# Maceió/AL) — habilitam o mapa e o relatório geográfico. Ajuste quando houver
# os endereços/pontos exatos.
COORDS = {
    "USF Aliomar Lins": (-9.5822, -35.7602),
    "USF CAIC Benedito Bentes": (-9.5751, -35.7555),
    "USF Carla Nogueira": (-9.5903, -35.7651),
    "USF Dídimo Otto": (-9.5704, -35.7482),
    "USF Frei Damião": (-9.5781, -35.7524),
    "USF Robson Cavalcante": (-9.5884, -35.7451),
    "CAPS Noraci Pedrosa": (-9.6012, -35.7402),
    "UPA Benedito Bentes": (-9.5835, -35.7583),
    "Hospital Portugal Ramalho": (-9.6331, -35.7352),
    "Hospital Ib Gatto": (-9.6487, -35.7221),
    "Hamilton Falcão": (-9.6603, -35.7108),
}

CONTAS = [
    ("aps.teste@matriciamente.local", "APS", "Ana", "APS Teste"),
    ("esp.teste@matriciamente.local", "ESPECIALIZADO", "Rafael", "Especialista Teste"),
    ("gestor.teste@matriciamente.local", "GESTOR", "Gabriela", "Gestora Teste"),
    ("admin.teste@matriciamente.local", "ADMIN", "Alex", "Admin Teste"),
]


class Command(BaseCommand):
    help = "Popula o piloto Benedito Bentes + contas de teste (idempotente)."

    def handle(self, *args, **options):
        if not _verdadeiro(os.environ.get("SEED_PILOTO", "")):
            self.stdout.write("seed_piloto: SEED_PILOTO não habilitada — pulando.")
            return

        senha = os.environ.get("SEED_TEST_PASSWORD", "Matriciamente@2026")

        # 1) Território
        territorio, _ = Territorio.objects.get_or_create(
            nome="Benedito Bentes",
            defaults={"servicos_referencia": SERVICOS_REFERENCIA},
        )
        if not territorio.servicos_referencia.strip():
            territorio.servicos_referencia = SERVICOS_REFERENCIA
            territorio.save(update_fields=["servicos_referencia"])

        # 2) USFs (origem)
        usf_por_nome = {}
        for nome, arquivo, area in USFS:
            u, _ = Unidade.objects.get_or_create(
                nome=nome,
                defaults={
                    "tipo": Unidade.Tipo.APS,
                    "municipio": "Maceió",
                    "uf": "AL",
                    "territorio": territorio,
                    "area_abrangencia": area,
                    "ativa": True,
                },
            )
            mudou = []
            if u.territorio_id != territorio.id:
                u.territorio = territorio
                mudou.append("territorio")
            if not u.area_abrangencia.strip():
                u.area_abrangencia = area
                mudou.append("area_abrangencia")
            if mudou:
                u.save(update_fields=mudou)
            caminho = os.path.join(MAPS_DIR, arquivo)
            if not u.mapa_cobertura and os.path.exists(caminho):
                with open(caminho, "rb") as fh:
                    u.mapa_cobertura.save(arquivo, File(fh), save=True)
            coord = COORDS.get(nome)
            if coord and u.latitude is None:
                u.latitude, u.longitude = coord
                u.save(update_fields=["latitude", "longitude"])
            usf_por_nome[nome] = u

        # 3) Destinos especializados
        dest = {}
        for nome, tipo in DESTINOS:
            u, _ = Unidade.objects.get_or_create(
                nome=nome,
                defaults={
                    "tipo": tipo,
                    "municipio": "Maceió",
                    "uf": "AL",
                    "ativa": True,
                },
            )
            coord = COORDS.get(nome)
            if coord and u.latitude is None:
                u.latitude, u.longitude = coord
                u.save(update_fields=["latitude", "longitude"])
            dest[nome] = u

        # 4) Contas de teste (uma por perfil)
        usf_carla = usf_por_nome.get("USF Carla Nogueira")
        users = {}
        for email, perfil, first, last in CONTAS:
            unidade = None
            if perfil == "APS":
                unidade = usf_carla
            elif perfil in ("ESPECIALIZADO", "GESTOR"):
                # Gestor gere a unidade de destino (CAPS Noraci): assim pode
                # alocar/realocar os especialistas dessa unidade nos casos.
                unidade = dest["CAPS Noraci Pedrosa"]
            u, _ = User.objects.get_or_create(
                email=email,
                defaults={
                    "username": email.split("@")[0],
                    "first_name": first,
                    "last_name": last,
                    "perfil": perfil,
                },
            )
            u.perfil = perfil
            u.unidade = unidade
            if perfil == "ADMIN":
                u.is_staff = True
                u.is_superuser = True
            u.set_password(senha)
            u.save()
            users[perfil] = u

        aps = users["APS"]
        esp = users["ESPECIALIZADO"]
        agora = timezone.now()

        # 5) Casos de exemplo (idempotente por prontuário)
        caps = dest["CAPS Noraci Pedrosa"]
        exemplos = [
            (
                "11144477735",
                "Adolescente com sintomas de ansiedade e automutilação.",
                caps,
                Caso.Estado.EM_DISCUSSAO,
                5,
                "",
            ),
            (
                "22255588846",
                "Paciente com uso abusivo de álcool; apoio do CAPS.",
                caps,
                Caso.Estado.ABERTO,
                2,
                "",
            ),
            (
                "33366699957",
                "Gestante de alto risco para avaliação de urgência.",
                dest["UPA Benedito Bentes"],
                Caso.Estado.AGUARDANDO_REUNIAO,
                9,
                "",
            ),
            (
                "12345678909",
                "Idoso com crise hipertensiva recorrente.",
                dest["Hospital Portugal Ramalho"],
                Caso.Estado.ABERTO,
                1,
                "",
            ),
            (
                "98765432100",
                "Transtorno depressivo encerrado com plano de cuidado.",
                caps,
                Caso.Estado.ENCERRADO,
                20,
                "Plano de cuidado compartilhado definido.",
            ),
            (
                "45678912364",
                "Criança com necessidade de avaliação especializada.",
                dest["Hospital Ib Gatto"],
                Caso.Estado.AGUARDANDO_COMPLEMENTO,
                14,
                "",
            ),
        ]
        casos = {}
        for pront, desc, destino, estado, dias, parecer in exemplos:
            if Caso.objects.filter(prontuario=pront).exists():
                casos[pront] = Caso.objects.get(prontuario=pront)
                continue
            caso = Caso(
                prontuario=pront,
                descricao=desc,
                unidade_origem=usf_carla,
                unidade_destino=destino,
                criador=aps,
            )
            caso._autor = aps
            caso.save()
            if estado != Caso.Estado.ABERTO:
                caso._autor = esp if destino == esp.unidade else aps
                caso.estado = estado
                if parecer:
                    caso.parecer_final = parecer
                caso.save()
            quando = agora - timedelta(days=dias)
            Caso.objects.filter(id=caso.id).update(created_at=quando, updated_at=quando)
            casos[pront] = caso

        # 6) Reuniões desta semana (só se o caso ainda não tem)
        base = timezone.localtime(agora).replace(minute=0, second=0, microsecond=0)

        def reuniao(caso, dt, dur, mod):
            if caso.reunioes.exists():
                return
            r = Reuniao.objects.create(
                caso=caso,
                data_hora=dt,
                duracao_minutos=dur,
                modalidade=mod,
                criado_por=aps,
            )
            r.participantes.add(aps, esp)

        reuniao(casos["11144477735"], base.replace(hour=14), 30, "ONLINE")
        reuniao(
            casos["22255588846"],
            (base + timedelta(days=1)).replace(hour=10),
            45,
            "PRESENCIAL",
        )
        reuniao(
            casos["98765432100"],
            (base + timedelta(days=3)).replace(hour=9),
            30,
            "ONLINE",
        )

        self.stdout.write(self.style.SUCCESS("seed_piloto: concluído."))
        self.stdout.write("Contas de teste (senha em SEED_TEST_PASSWORD):")
        for email, perfil, *_ in CONTAS:
            self.stdout.write(f"  [{perfil}] {email}")


def _verdadeiro(valor):
    return str(valor).strip().lower() in ("1", "true", "yes", "on", "sim")
