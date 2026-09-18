from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from rest_framework.test import APITestCase

from accounts.models import Unidade
from casos.models import Caso

User = get_user_model()


class CacheRelatoriosTests(APITestCase):
    """Cache de dashboards + invalidacao em mutacoes (S10-05)."""

    def setUp(self):
        cache.clear()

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
        cls.gestor = User.objects.create_user(
            username="gestor",
            email="g@t.com",
            password="x",
            perfil=User.Perfil.GESTOR,
        )
        Caso.objects.create(
            prontuario="P1",
            descricao="d",
            unidade_origem=cls.ubs,
            unidade_destino=cls.caps,
            criador=cls.aps,
        )

    def _novo_caso(self, p):
        return Caso.objects.create(
            prontuario=p,
            descricao="d",
            unidade_origem=self.ubs,
            unidade_destino=self.caps,
            criador=self.aps,
        )

    def test_segunda_chamada_usa_cache(self):
        self.client.force_authenticate(self.gestor)
        with patch(
            "relatorios.views.metrics.resumo", wraps=None, return_value={"total": 1}
        ) as mock_resumo:
            self.client.get("/api/relatorios/resumo/")
            self.client.get("/api/relatorios/resumo/")
            self.assertEqual(mock_resumo.call_count, 1)  # 2a chamada = cache hit

    def test_mutacao_invalida_cache(self):
        self.client.force_authenticate(self.gestor)
        r1 = self.client.get("/api/relatorios/resumo/").data
        self.assertEqual(r1["total"], 1)
        # cria novo caso -> signal invalida o cache
        self._novo_caso("P2")
        r2 = self.client.get("/api/relatorios/resumo/").data
        self.assertEqual(r2["total"], 2)
