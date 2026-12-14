"""Cifra em repouso os campos clínicos já existentes (LGPD — S11-02).

Relê cada caso e regrava os campos sensíveis: o `EncryptedTextField` cifra no
`get_prep_value`. Idempotente (valor já cifrado é decifrado ao ler e recifrado
ao gravar). Reversível para no-op: os dados permanecem legíveis pela app.
"""

from django.db import migrations

CAMPOS = [
    "descricao",
    "parecer_final",
    "conduta",
    "plano_acompanhamento",
    "sinais_alerta",
]


def cifrar(apps, schema_editor):
    Caso = apps.get_model("casos", "Caso")
    for caso in Caso.objects.all().iterator():
        caso.save(update_fields=CAMPOS)


def noop(apps, schema_editor):
    # Nada a desfazer: a app continua lendo os valores cifrados.
    pass


class Migration(migrations.Migration):

    dependencies = [
        ("casos", "0016_alter_caso_conduta_alter_caso_descricao_and_more"),
    ]

    operations = [migrations.RunPython(cifrar, noop)]
