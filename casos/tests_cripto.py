"""Criptografia em repouso dos campos clínicos (LGPD — S11-02)."""

from django.contrib.auth import get_user_model
from django.db import connection
from rest_framework.test import APITestCase

from accounts.models import Unidade
from casos.fields import get_fernet
from casos.models import Caso

User = get_user_model()


class CriptografiaRepousoTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.ubs = Unidade.objects.create(nome="UBS A", tipo=Unidade.Tipo.APS)
        cls.caps = Unidade.objects.create(nome="CAPS II", tipo=Unidade.Tipo.CAPS)
        cls.aps = User.objects.create_user(
            username="aps",
            email="aps@t.com",
            password="x",
            perfil=User.Perfil.APS,
            unidade=cls.ubs,
        )

    def _caso(self):
        return Caso.objects.create(
            prontuario="11144477735",
            descricao="paciente com ideação suicida",
            parecer_final="laudo confidencial",
            conduta="manter sertralina",
            unidade_origem=self.ubs,
            unidade_destino=self.caps,
            criador=self.aps,
        )

    def test_banco_guarda_cifrado(self):
        caso = self._caso()
        with connection.cursor() as cur:
            cur.execute(
                "SELECT descricao, parecer_final, conduta FROM casos_caso "
                "WHERE id = %s",
                [caso.id],
            )
            descricao, parecer, conduta = cur.fetchone()
        # Texto puro não aparece no banco.
        self.assertNotIn("ideação", descricao)
        self.assertNotIn("confidencial", parecer)
        self.assertNotIn("sertralina", conduta)
        # E o valor é um token Fernet decifrável.
        self.assertEqual(
            get_fernet().decrypt(descricao.encode()).decode(),
            "paciente com ideação suicida",
        )

    def test_leitura_transparente(self):
        caso = self._caso()
        lido = Caso.objects.get(pk=caso.pk)
        self.assertEqual(lido.descricao, "paciente com ideação suicida")
        self.assertEqual(lido.parecer_final, "laudo confidencial")
        self.assertEqual(lido.conduta, "manter sertralina")

    def test_campo_vazio_fica_vazio(self):
        caso = self._caso()
        caso.sinais_alerta = ""
        caso.save(update_fields=["sinais_alerta"])
        with connection.cursor() as cur:
            cur.execute("SELECT sinais_alerta FROM casos_caso WHERE id = %s", [caso.id])
            (valor,) = cur.fetchone()
        self.assertEqual(valor, "")
