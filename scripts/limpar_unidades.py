# -*- coding: utf-8 -*-
"""
Remove as unidades de demonstracao, mantendo apenas as 6 USFs do territorio
Benedito Bentes. Unidade referenciada por caso (FK PROTECT) nao e apagada:
e apenas desativada (ativa=False), de forma reversivel.

    docker compose run --rm backend python manage.py shell < scripts/limpar_unidades.py
"""

from django.db.models import ProtectedError

from accounts.models import Unidade

MANTER = {
    "USF Aliomar Lins",
    "USF CAIC Benedito Bentes",
    "USF Carla Nogueira",
    "USF Dídimo Otto",
    "USF Frei Damião",
    "USF Robson Cavalcante",
}

apagadas, desativadas, mantidas = [], [], []

for u in Unidade.objects.all().order_by("nome"):
    if u.nome in MANTER:
        mantidas.append(u.nome)
        continue
    try:
        nome = u.nome
        u.delete()
        apagadas.append(nome)
    except ProtectedError:
        if u.ativa:
            u.ativa = False
            u.save(update_fields=["ativa"])
        desativadas.append(u.nome)

print("Mantidas (%d):" % len(mantidas))
for n in mantidas:
    print("  +", n)
print("Apagadas (%d):" % len(apagadas))
for n in apagadas:
    print("  -", n)
print("Desativadas por terem casos vinculados (%d):" % len(desativadas))
for n in desativadas:
    print("  ~", n)
