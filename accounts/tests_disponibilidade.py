"""Disponibilidade semanal autodeclarada (perfil)."""

from rest_framework import status
from rest_framework.test import APITestCase

from .models import Disponibilidade
from .tests import make_user

URL = "/api/auth/me/disponibilidade/"


class DisponibilidadeTests(APITestCase):
    def setUp(self):
        self.user = make_user("ESPECIALIZADO")
        self.client.force_authenticate(self.user)

    def test_anonimo_401(self):
        self.client.logout()
        self.assertEqual(self.client.get(URL).status_code, 401)

    def test_get_vazio(self):
        self.assertEqual(self.client.get(URL).data, [])

    def test_put_substitui_blocos(self):
        payload = [
            {"dia_semana": 0, "hora_inicio": "09:00", "hora_fim": "12:00"},
            {"dia_semana": 2, "hora_inicio": "14:00", "hora_fim": "17:00"},
        ]
        resp = self.client.put(URL, payload, format="json")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(resp.data), 2)
        self.assertEqual(self.user.disponibilidades.count(), 2)

        # PUT novamente substitui tudo (idempotente).
        resp2 = self.client.put(
            URL,
            [{"dia_semana": 4, "hora_inicio": "08:00", "hora_fim": "10:00"}],
            format="json",
        )
        self.assertEqual(len(resp2.data), 1)
        self.assertEqual(self.user.disponibilidades.count(), 1)
        self.assertEqual(self.user.disponibilidades.first().dia_semana, 4)

    def test_put_rejeita_intervalo_invalido(self):
        resp = self.client.put(
            URL,
            [{"dia_semana": 0, "hora_inicio": "12:00", "hora_fim": "09:00"}],
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_disponibilidade_e_por_usuario(self):
        self.client.put(
            URL,
            [{"dia_semana": 0, "hora_inicio": "09:00", "hora_fim": "12:00"}],
            format="json",
        )
        outro = make_user("APS", username="outro", email="outro@test.com")
        Disponibilidade.objects.create(
            usuario=outro, dia_semana=1, hora_inicio="08:00", hora_fim="09:00"
        )
        # O GET só traz os do usuário autenticado.
        self.assertEqual(len(self.client.get(URL).data), 1)
