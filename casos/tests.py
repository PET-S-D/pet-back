from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APITestCase

from accounts.models import Unidade

from .models import Caso

User = get_user_model()


class CasoModelTests(TestCase):
    """Testes de sanidade do modelo Caso (S2-01)."""

    @classmethod
    def setUpTestData(cls):
        cls.origem = Unidade.objects.create(nome="UBS Centro", tipo=Unidade.Tipo.APS)
        cls.destino = Unidade.objects.create(nome="CAPS II", tipo=Unidade.Tipo.CAPS)
        cls.aps = User.objects.create_user(
            username="aps1",
            email="aps1@test.com",
            password="x",
            first_name="Ana",
            last_name="Paula",
            perfil=User.Perfil.APS,
            unidade=cls.origem,
        )

    def _novo_caso(self, **kwargs):
        defaults = dict(
            prontuario="PRT-001",
            descricao="Paciente com quadro de ansiedade para discussão.",
            unidade_origem=self.origem,
            unidade_destino=self.destino,
            criador=self.aps,
        )
        defaults.update(kwargs)
        return Caso.objects.create(**defaults)

    def test_estado_inicial_default_aberto(self):
        caso = self._novo_caso()
        self.assertEqual(caso.estado, Caso.Estado.ABERTO)

    def test_timestamps_preenchidos(self):
        caso = self._novo_caso()
        self.assertIsNotNone(caso.created_at)
        self.assertIsNotNone(caso.updated_at)

    def test_str_inclui_id_e_estado(self):
        caso = self._novo_caso()
        self.assertIn(f"#{caso.pk}", str(caso))
        self.assertIn("Aberto", str(caso))

    def test_seis_estados_disponiveis(self):
        self.assertEqual(len(Caso.Estado.choices), 6)

    def test_related_names_das_fks(self):
        caso = self._novo_caso()
        self.assertIn(caso, self.origem.casos_originados.all())
        self.assertIn(caso, self.destino.casos_recebidos.all())
        self.assertIn(caso, self.aps.casos_criados.all())

    def test_ordenacao_mais_recente_primeiro(self):
        c1 = self._novo_caso(prontuario="PRT-A")
        c2 = self._novo_caso(prontuario="PRT-B")
        casos = list(Caso.objects.all())
        self.assertEqual(casos[0], c2)
        self.assertEqual(casos[1], c1)


class CasoCreateTests(APITestCase):
    """Testes do endpoint POST /api/casos/ (S2-02)."""

    URL = "/api/casos/"

    @classmethod
    def setUpTestData(cls):
        cls.ubs = Unidade.objects.create(nome="UBS Centro", tipo=Unidade.Tipo.APS)
        cls.caps = Unidade.objects.create(nome="CAPS II", tipo=Unidade.Tipo.CAPS)

        cls.aps = User.objects.create_user(
            username="aps1",
            email="aps1@test.com",
            password="x",
            first_name="Ana",
            last_name="Paula",
            perfil=User.Perfil.APS,
            unidade=cls.ubs,
        )
        cls.aps_sem_unidade = User.objects.create_user(
            username="aps2",
            email="aps2@test.com",
            password="x",
            first_name="Bia",
            last_name="Souza",
            perfil=User.Perfil.APS,
        )
        cls.especialista = User.objects.create_user(
            username="esp1",
            email="esp1@test.com",
            password="x",
            first_name="Caio",
            last_name="Lima",
            perfil=User.Perfil.ESPECIALIZADO,
            unidade=cls.caps,
        )

    def _payload(self, **kwargs):
        data = dict(
            prontuario="PRT-001",
            descricao="Paciente para discussão.",
            unidade_destino=self.caps.id,
        )
        data.update(kwargs)
        return data

    def test_aps_cria_caso_com_sucesso(self):
        self.client.force_authenticate(self.aps)
        resp = self.client.post(self.URL, self._payload())
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(resp.data["estado"], Caso.Estado.ABERTO)
        self.assertEqual(resp.data["criador"], self.aps.id)
        self.assertEqual(resp.data["unidade_origem"], self.ubs.id)
        self.assertEqual(resp.data["unidade_destino"], self.caps.id)

    def test_estado_e_criador_do_payload_sao_ignorados(self):
        self.client.force_authenticate(self.aps)
        resp = self.client.post(
            self.URL,
            self._payload(
                estado=Caso.Estado.ENCERRADO,
                criador=self.especialista.id,
                unidade_origem=self.caps.id,
            ),
        )
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(resp.data["estado"], Caso.Estado.ABERTO)
        self.assertEqual(resp.data["criador"], self.aps.id)
        self.assertEqual(resp.data["unidade_origem"], self.ubs.id)

    def test_destino_nao_especializado_retorna_400(self):
        self.client.force_authenticate(self.aps)
        resp = self.client.post(self.URL, self._payload(unidade_destino=self.ubs.id))
        self.assertEqual(resp.status_code, 400)
        self.assertIn("unidade_destino", resp.data)

    def test_aps_sem_unidade_retorna_400(self):
        self.client.force_authenticate(self.aps_sem_unidade)
        resp = self.client.post(self.URL, self._payload())
        self.assertEqual(resp.status_code, 400)
        self.assertIn("unidade_origem", resp.data)

    def test_especialista_nao_pode_criar_403(self):
        self.client.force_authenticate(self.especialista)
        resp = self.client.post(self.URL, self._payload())
        self.assertEqual(resp.status_code, 403)

    def test_anonimo_nao_pode_criar_401(self):
        resp = self.client.post(self.URL, self._payload())
        self.assertEqual(resp.status_code, 401)

    def test_campos_obrigatorios_faltando_retorna_400(self):
        self.client.force_authenticate(self.aps)
        resp = self.client.post(self.URL, {"prontuario": "PRT-X"})
        self.assertEqual(resp.status_code, 400)
        self.assertIn("descricao", resp.data)
        self.assertIn("unidade_destino", resp.data)
