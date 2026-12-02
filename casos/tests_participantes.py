from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

from accounts.models import Unidade

from .models import Caso

User = get_user_model()


class ParticipantesExtraTests(APITestCase):
    """Adicionar/remover convidados na discussão do caso."""

    @classmethod
    def setUpTestData(cls):
        cls.ubs = Unidade.objects.create(nome="UBS", tipo=Unidade.Tipo.APS)
        cls.caps = Unidade.objects.create(nome="CAPS", tipo=Unidade.Tipo.CAPS)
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
        # Profissional de outra unidade, sem papel natural no caso.
        cls.outro = User.objects.create_user(
            username="outro",
            email="outro@t.com",
            password="x",
            first_name="Caio",
            last_name="Souza",
            perfil=User.Perfil.ESPECIALIZADO,
            unidade=Unidade.objects.create(nome="CAPS 2", tipo=Unidade.Tipo.CAPS),
        )
        cls.caso = Caso.objects.create(
            prontuario="11144477735",
            descricao="Caso para participantes.",
            unidade_origem=cls.ubs,
            unidade_destino=cls.caps,
            criador=cls.aps,
        )

    def _url(self, uid=None):
        base = f"/api/casos/{self.caso.id}/participantes/"
        return f"{base}{uid}/" if uid else base

    def test_criador_adiciona_convidado(self):
        self.client.force_authenticate(self.aps)
        resp = self.client.post(self._url(), {"usuario": self.outro.id})
        self.assertEqual(resp.status_code, 201, resp.data)
        convidados = [c["id"] for c in resp.data["convidados"]]
        self.assertIn(self.outro.id, convidados)

    def test_convidado_passa_a_ver_e_comentar(self):
        self.caso.participantes_extra.add(self.outro)
        self.client.force_authenticate(self.outro)
        # vê o caso (fora do escopo natural dele)
        self.assertEqual(
            self.client.get(f"/api/casos/{self.caso.id}/").status_code, 200
        )
        # comenta
        resp = self.client.post(
            f"/api/casos/{self.caso.id}/comentarios/", {"texto": "ajudando"}
        )
        self.assertEqual(resp.status_code, 201, resp.data)

    def test_convidado_nao_transiciona(self):
        self.caso.participantes_extra.add(self.outro)
        self.client.force_authenticate(self.outro)
        resp = self.client.post(
            f"/api/casos/{self.caso.id}/transicao/",
            {"estado": Caso.Estado.EM_DISCUSSAO},
        )
        self.assertIn(resp.status_code, (400, 403))
        self.caso.refresh_from_db()
        self.assertEqual(self.caso.estado, Caso.Estado.ABERTO)

    def test_nao_participante_nao_adiciona(self):
        self.client.force_authenticate(self.outro)  # ainda não é participante
        resp = self.client.post(self._url(), {"usuario": self.esp.id})
        # fora do escopo: não enxerga o caso (404) nem pode gerir (403)
        self.assertIn(resp.status_code, (403, 404))

    def test_remover_convidado(self):
        self.caso.participantes_extra.add(self.outro)
        self.client.force_authenticate(self.aps)
        resp = self.client.delete(self._url(self.outro.id))
        self.assertEqual(resp.status_code, 204)
        self.assertFalse(
            self.caso.participantes_extra.filter(id=self.outro.id).exists()
        )

    def test_disponiveis_exclui_quem_ja_participa(self):
        self.client.force_authenticate(self.aps)
        data = self.client.get(
            f"/api/casos/{self.caso.id}/participantes-disponiveis/"
        ).data
        ids = [u["id"] for u in data]
        self.assertNotIn(self.aps.id, ids)  # criador
        self.assertNotIn(self.esp.id, ids)  # especialista do destino
        self.assertIn(self.outro.id, ids)
