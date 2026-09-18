from django.contrib.auth import get_user_model
from django.test import override_settings
from rest_framework.test import APITestCase

from accounts.models import Unidade
from casos.models import Caso

User = get_user_model()

SEM_CACHE = {"default": {"BACKEND": "django.core.cache.backends.dummy.DummyCache"}}


@override_settings(CACHES=SEM_CACHE)
class QueryCountTests(APITestCase):
    """Guardas contra N+1 nas listagens (S10-04)."""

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

    def _casos(self, n):
        for i in range(n):
            Caso.objects.create(
                prontuario=f"P{i}",
                descricao="d",
                unidade_origem=self.ubs,
                unidade_destino=self.caps,
                criador=self.aps,
            )

    def test_lista_casos_nao_escala_com_linhas(self):
        # o numero de queries deve ser o mesmo com 1 ou com 10 casos (sem N+1)
        self.client.force_authenticate(self.aps)
        self._casos(1)
        with self.assertNumQueries(self._contar()):
            self.client.get("/api/casos/")
        self._casos(9)
        with self.assertNumQueries(self._contar()):
            self.client.get("/api/casos/")

    def _contar(self):
        # captura o numero de queries de uma chamada de listagem
        from django.test.utils import CaptureQueriesContext
        from django.db import connection

        self.client.force_authenticate(self.aps)
        with CaptureQueriesContext(connection) as ctx:
            self.client.get("/api/casos/")
        return len(ctx)
