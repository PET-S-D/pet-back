# -*- coding: utf-8 -*-
"""
Seed do território Benedito Bentes + 6 USFs com mapa de cobertura.

Rodar dentro do container (django ja configurado pelo manage.py shell):

    docker compose run --rm backend python manage.py shell < scripts/seed_cobertura.py

Idempotente: usa get_or_create por nome e so (re)anexa o mapa se ainda nao houver.
Imagens em scripts/seed_cobertura_maps/ (montadas em /app).
"""

import os

from django.core.files import File

from accounts.models import Territorio, Unidade

# Caminho dentro do container (repo montado em /app).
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

# nome, arquivo do mapa, equipamentos sociais marcados no mapa (area_abrangencia)
USFS = [
    (
        "USF Aliomar Lins",
        "aliomar_lins.webp",
        "Equipamentos sociais no território:\n"
        "- Ponto 6 (temporário)\n"
        "- Instituição de matriz africana",
    ),
    (
        "USF CAIC Benedito Bentes",
        "caic.webp",
        "Equipamentos sociais no território:\n"
        "- Casa de Atividades Novo Horizonte\n"
        "- CEPEC\n"
        "- Igreja Assembleia de Deus",
    ),
    (
        "USF Carla Nogueira",
        "carla_nogueira.webp",
        "Equipamentos sociais no território:\n"
        "- Escola Estadual Dr. Francisco Mello\n"
        "- Instituto Agiliza\n"
        "- Escola de Ensino Fundamental Selma Bandeira\n"
        "- Associação dos Moradores do Selma Bandeira\n"
        "- AFAEAL\n"
        "- Associação de Moradores do Paulo Bandeira\n"
        "- Escola Municipal Dra. Elizabeth Anne Lyra Lopes de Farias",
    ),
    (
        "USF Dídimo Otto",
        "didimo_otto.webp",
        "Equipamentos sociais no território:\n"
        "- Projeto Jalom e Simone\n"
        "- Igreja evangélica\n"
        "- Instituto Renascer",
    ),
    (
        "USF Frei Damião",
        "frei_damiao.webp",
        "Equipamentos sociais no território:\n"
        "- CEU das Artes\n"
        "- Instituto Pereira\n"
        "- Escola Municipal Frei Damião\n"
        "- Instituto IFC\n"
        "- Instituto de Desenvolvimento e Proteção Social (Instituto Acudir)",
    ),
    (
        "USF Robson Cavalcante",
        "robson_cavalcante.webp",
        "Equipamentos sociais no território:\n"
        "- Campo Society\n"
        "- Cadastro Único Benedito Bentes\n"
        "- Arena esportiva Sorriso II\n"
        "- Associação Cidade Sorriso II\n"
        "- Instituto Mizpah",
    ),
]

territorio, criado_t = Territorio.objects.get_or_create(
    nome="Benedito Bentes",
    defaults={"servicos_referencia": SERVICOS_REFERENCIA},
)
if not criado_t and not territorio.servicos_referencia.strip():
    territorio.servicos_referencia = SERVICOS_REFERENCIA
    territorio.save(update_fields=["servicos_referencia"])
print(f"Territorio: {territorio.nome} ({'criado' if criado_t else 'existente'})")

for nome, arquivo, area in USFS:
    unidade, criado = Unidade.objects.get_or_create(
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
    if not criado:
        if unidade.territorio_id != territorio.id:
            unidade.territorio = territorio
            mudou.append("territorio")
        if not unidade.area_abrangencia.strip():
            unidade.area_abrangencia = area
            mudou.append("area_abrangencia")
        if mudou:
            unidade.save(update_fields=mudou)

    caminho = os.path.join(MAPS_DIR, arquivo)
    if not unidade.mapa_cobertura:
        with open(caminho, "rb") as fh:
            unidade.mapa_cobertura.save(arquivo, File(fh), save=True)
        mudou.append("mapa_cobertura")

    status = (
        "criada" if criado else ("atualizada: " + ", ".join(mudou) if mudou else "ok")
    )
    print(f"  {nome}: {status}")

print("Seed concluido.")
