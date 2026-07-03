from django.contrib.auth import get_user_model
from django.test import TestCase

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
