import datetime as dt

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APITestCase

from accounts.models import Disponibilidade, Especialidade, Unidade

from .sugestoes import overlap_disponibilidade

User = get_user_model()


def _bloco(user, dia, ini, fim):
    Disponibilidade.objects.create(
        usuario=user,
        dia_semana=dia,
        hora_inicio=dt.time(ini, 0),
        hora_fim=dt.time(fim, 0),
    )


class OverlapTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.a = User.objects.create_user(username="a", email="a@t.com", password="x")
        cls.b = User.objects.create_user(username="b", email="b@t.com", password="x")

    def test_sem_disponibilidade_zero(self):
        self.assertEqual(overlap_disponibilidade([self.a.id], [self.b.id]), (0, 0))

    def test_sobreposicao_minutos(self):
        _bloco(self.a, 0, 8, 12)  # seg 08-12
        _bloco(self.b, 0, 10, 14)  # seg 10-14 -> overlap 10-12 = 120min
        blocos, minutos = overlap_disponibilidade([self.a.id], [self.b.id])
        self.assertEqual(blocos, 1)
        self.assertEqual(minutos, 120)

    def test_dias_diferentes_sem_overlap(self):
        _bloco(self.a, 0, 8, 12)
        _bloco(self.b, 1, 8, 12)
        self.assertEqual(overlap_disponibilidade([self.a.id], [self.b.id]), (0, 0))


class SugeridasEndpointTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.esp_area = Especialidade.objects.create(nome="Psiquiatria")
        cls.ubs = Unidade.objects.create(nome="UBS", tipo=Unidade.Tipo.APS)
        cls.caps_a = Unidade.objects.create(nome="CAPS A", tipo=Unidade.Tipo.CAPS)
        cls.caps_b = Unidade.objects.create(nome="CAPS B", tipo=Unidade.Tipo.CAPS)
        cls.caps_a.especialidades.add(cls.esp_area)
        cls.caps_b.especialidades.add(cls.esp_area)

        cls.aps = User.objects.create_user(
            username="aps",
            email="aps@t.com",
            password="x",
            perfil=User.Perfil.APS,
            unidade=cls.ubs,
        )
        # Especialista do CAPS A com horário coincidente com a APS.
        cls.esp_a = User.objects.create_user(
            username="ea",
            email="ea@t.com",
            password="x",
            perfil=User.Perfil.ESPECIALIZADO,
            unidade=cls.caps_a,
        )
        _bloco(cls.aps, 0, 8, 12)
        _bloco(cls.esp_a, 0, 9, 11)  # overlap 9-11 com a APS
        # CAPS B sem especialista com disponibilidade -> overlap 0

    def test_ranking_por_horario_comum(self):
        self.client.force_authenticate(self.aps)
        resp = self.client.get(
            "/api/auth/unidades/sugeridas/",
            {"especialidade": self.esp_area.id},
        )
        self.assertEqual(resp.status_code, 200)
        nomes = [u["nome"] for u in resp.data]
        self.assertEqual(nomes[0], "CAPS A")  # mais horário em comum primeiro
        self.assertEqual(resp.data[0]["blocos_comuns"], 1)
        self.assertGreater(resp.data[0]["minutos_comuns"], 0)
