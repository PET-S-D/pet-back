"""Fase 2: sugestão de horário por disponibilidade + checagem (negociação)."""

from datetime import datetime, time, timedelta

from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework.test import APITestCase

from accounts.models import Disponibilidade, Unidade
from casos.models import Caso

User = get_user_model()


class SugestoesTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.ubs = Unidade.objects.create(nome="UBS A", tipo=Unidade.Tipo.APS)
        cls.caps = Unidade.objects.create(nome="CAPS II", tipo=Unidade.Tipo.CAPS)
        cls.aps = User.objects.create_user(
            username="aps",
            email="aps@t.com",
            password="x",
            first_name="Ana",
            perfil=User.Perfil.APS,
            unidade=cls.ubs,
        )
        cls.esp = User.objects.create_user(
            username="esp",
            email="esp@t.com",
            password="x",
            first_name="Rafa",
            perfil=User.Perfil.ESPECIALIZADO,
            unidade=cls.caps,
        )
        cls.caso = Caso.objects.create(
            prontuario="P1",
            descricao="d",
            unidade_origem=cls.ubs,
            unidade_destino=cls.caps,
            criador=cls.aps,
        )
        # Ambos livres de manhã em todos os dias úteis; coincide seg-sex.
        for u in (cls.aps, cls.esp):
            for dow in range(0, 5):
                Disponibilidade.objects.create(
                    usuario=u,
                    dia_semana=dow,
                    hora_inicio=time(9, 0),
                    hora_fim=time(12, 0),
                )

    def _url(self, path, **params):
        q = "&".join(f"{k}={v}" for k, v in params.items())
        return f"/api/reunioes/{path}/?{q}"

    def test_sugestoes_retorna_slots_de_manha(self):
        self.client.force_authenticate(self.aps)
        data = self.client.get(
            self._url("sugestoes", caso=self.caso.id, duracao=60)
        ).data
        self.assertTrue(len(data["sugestoes"]) > 0)
        # Todos os slots caem entre 09:00 e 11:00 (cabe 60min até as 12h).
        for iso in data["sugestoes"]:
            hora = timezone.localtime(datetime.fromisoformat(iso)).time()
            self.assertGreaterEqual(hora, time(9, 0))
            self.assertLessEqual(hora, time(11, 0))
        self.assertEqual(len(data["participantes"]), 2)

    def test_sugestoes_vazio_sem_interseccao(self):
        # esp só disponível à tarde -> sem interseção com aps (manhã).
        Disponibilidade.objects.filter(usuario=self.esp).delete()
        for dow in range(0, 5):
            Disponibilidade.objects.create(
                usuario=self.esp,
                dia_semana=dow,
                hora_inicio=time(14, 0),
                hora_fim=time(17, 0),
            )
        self.client.force_authenticate(self.aps)
        data = self.client.get(
            self._url("sugestoes", caso=self.caso.id, duracao=60)
        ).data
        self.assertEqual(data["sugestoes"], [])

    def test_nao_participante_403(self):
        outro = User.objects.create_user(
            username="x", email="x@t.com", password="x", perfil=User.Perfil.APS
        )
        self.client.force_authenticate(outro)
        resp = self.client.get(self._url("sugestoes", caso=self.caso.id))
        self.assertEqual(resp.status_code, 403)

    def test_checar_aponta_fora_da_disponibilidade(self):
        # Próxima segunda às 15h -> fora da disponibilidade (manhã) de ambos.
        hoje = timezone.localdate()
        prox_seg = hoje + timedelta(days=(7 - hoje.weekday()) % 7 or 7)
        dt = timezone.make_aware(datetime.combine(prox_seg, time(15, 0)))
        self.client.force_authenticate(self.aps)
        data = self.client.get(
            self._url(
                "checar-horario",
                caso=self.caso.id,
                data_hora=dt.isoformat(),
                duracao=60,
            )
        ).data
        self.assertIn("Ana", data["fora_disponibilidade"])
        self.assertIn("Rafa", data["fora_disponibilidade"])

    def test_checar_horario_dentro_nao_aponta(self):
        hoje = timezone.localdate()
        prox_seg = hoje + timedelta(days=(7 - hoje.weekday()) % 7 or 7)
        dt = timezone.make_aware(datetime.combine(prox_seg, time(9, 30)))
        self.client.force_authenticate(self.aps)
        data = self.client.get(
            self._url(
                "checar-horario",
                caso=self.caso.id,
                data_hora=dt.isoformat(),
                duracao=60,
            )
        ).data
        self.assertEqual(data["fora_disponibilidade"], [])
