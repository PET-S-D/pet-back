from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

from accounts.models import Unidade
from casos.models import Caso

User = get_user_model()


class EquipeUnidadeTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.ubs = Unidade.objects.create(nome="UBS", tipo=Unidade.Tipo.APS)
        cls.caps = Unidade.objects.create(nome="CAPS A", tipo=Unidade.Tipo.CAPS)
        cls.caps2 = Unidade.objects.create(nome="CAPS B", tipo=Unidade.Tipo.CAPS)
        cls.aps = User.objects.create_user(
            username="a",
            email="a@t.com",
            password="x",
            perfil=User.Perfil.APS,
            unidade=cls.ubs,
        )
        cls.esp = User.objects.create_user(
            username="e",
            email="e@t.com",
            password="x",
            first_name="Rafa",
            perfil=User.Perfil.ESPECIALIZADO,
            unidade=cls.caps,
        )
        cls.esp_outra = User.objects.create_user(
            username="eo",
            email="eo@t.com",
            password="x",
            perfil=User.Perfil.ESPECIALIZADO,
            unidade=cls.caps2,
        )
        cls.gestor = User.objects.create_user(
            username="g",
            email="g@t.com",
            password="x",
            perfil=User.Perfil.GESTOR,
            unidade=cls.caps,
        )
        c = Caso.objects.create(
            prontuario="11144477735",
            descricao="d",
            unidade_origem=cls.ubs,
            unidade_destino=cls.caps,
            criador=cls.aps,
            responsavel=cls.esp,
        )
        c.estado = Caso.Estado.EM_DISCUSSAO
        c._autor = cls.esp
        c.save()

    def test_gestor_lista_equipe_com_carga(self):
        self.client.force_authenticate(self.gestor)
        data = self.client.get("/api/auth/equipe/").data
        ids = [m["id"] for m in data]
        self.assertIn(self.esp.id, ids)
        self.assertNotIn(self.esp_outra.id, ids)  # de outra unidade
        membro = next(m for m in data if m["id"] == self.esp.id)
        self.assertEqual(membro["casos_ativos"], 1)

    def test_gestor_desativa_membro(self):
        self.client.force_authenticate(self.gestor)
        resp = self.client.patch(
            f"/api/auth/equipe/{self.esp.id}/ativo/", {"is_active": False}
        )
        self.assertEqual(resp.status_code, 200, resp.data)
        self.esp.refresh_from_db()
        self.assertFalse(self.esp.is_active)

    def test_gestor_nao_gere_outra_unidade(self):
        self.client.force_authenticate(self.gestor)
        resp = self.client.patch(
            f"/api/auth/equipe/{self.esp_outra.id}/ativo/", {"is_active": False}
        )
        self.assertEqual(resp.status_code, 403)

    def test_aps_nao_acessa_equipe(self):
        self.client.force_authenticate(self.aps)
        self.assertEqual(self.client.get("/api/auth/equipe/").status_code, 403)
