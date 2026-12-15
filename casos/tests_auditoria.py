"""Auditoria de acessos por paciente (LGPD)."""

from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

from accounts.models import Unidade
from casos.models import AcessoCaso, Caso

User = get_user_model()

CPF = "11144477735"


class AcessosPacienteTests(APITestCase):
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
        cls.esp = User.objects.create_user(
            username="esp",
            email="esp@t.com",
            password="x",
            perfil=User.Perfil.ESPECIALIZADO,
            unidade=cls.caps,
        )
        cls.admin = User.objects.create_user(
            username="adm",
            email="adm@t.com",
            password="x",
            perfil=User.Perfil.ADMIN,
            is_staff=True,
            is_superuser=True,
        )
        cls.caso = Caso.objects.create(
            prontuario=CPF,
            descricao="x",
            unidade_origem=cls.ubs,
            unidade_destino=cls.caps,
            criador=cls.aps,
        )
        AcessoCaso.objects.create(caso=cls.caso, usuario=cls.esp)
        AcessoCaso.objects.create(caso=cls.caso, usuario=cls.aps)

    def _url(self, cpf=CPF):
        return f"/api/casos/acessos-paciente/?cpf={cpf}"

    def test_admin_ve_acessos_do_paciente(self):
        self.client.force_authenticate(self.admin)
        resp = self.client.get(self._url())
        self.assertEqual(resp.status_code, 200, resp.data)
        self.assertEqual(resp.data["casos"], 1)
        self.assertEqual(len(resp.data["acessos"]), 2)

    def test_aceita_cpf_formatado(self):
        self.client.force_authenticate(self.admin)
        resp = self.client.get(self._url("111.444.777-35"))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(resp.data["acessos"]), 2)

    def test_aps_nao_pode(self):
        self.client.force_authenticate(self.aps)
        resp = self.client.get(self._url())
        self.assertEqual(resp.status_code, 403)

    def test_cpf_obrigatorio(self):
        self.client.force_authenticate(self.admin)
        resp = self.client.get("/api/casos/acessos-paciente/")
        self.assertEqual(resp.status_code, 400)

    def test_export_csv(self):
        self.client.force_authenticate(self.admin)
        resp = self.client.get(self._url() + "&formato=csv")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("text/csv", resp["Content-Type"])
        self.assertTrue(resp.content.startswith(b"\xef\xbb\xbf"))  # BOM p/ Excel
        corpo = resp.content.decode("utf-8-sig")
        self.assertIn("caso_id,usuario,perfil,quando", corpo)
        # 2 acessos semeados + cabeçalho.
        self.assertEqual(len([ln for ln in corpo.splitlines() if ln.strip()]), 3)
