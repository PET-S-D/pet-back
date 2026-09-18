from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APITestCase

from accounts.models import Unidade
from casos.models import Caso

from .models import GoogleCredential, Reuniao

User = get_user_model()


class GoogleStatusTests(APITestCase):
    """Status da integração (S7-01)."""

    def setUp(self):
        self.user = User.objects.create_user(
            username="u", email="u@t.com", password="x", perfil=User.Perfil.APS
        )
        self.client.force_authenticate(self.user)

    @override_settings(GOOGLE_CALENDAR_ENABLED=False)
    def test_status_desabilitado(self):
        resp = self.client.get("/api/google/status/")
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(resp.data["habilitado"])
        self.assertFalse(resp.data["conectado"])

    @override_settings(GOOGLE_CALENDAR_ENABLED=True)
    def test_status_habilitado_e_conectado(self):
        GoogleCredential.objects.create(usuario=self.user, refresh_token="rt")
        resp = self.client.get("/api/google/status/")
        self.assertTrue(resp.data["habilitado"])
        self.assertTrue(resp.data["conectado"])

    @override_settings(GOOGLE_CALENDAR_ENABLED=False)
    def test_auth_url_sem_config_400(self):
        resp = self.client.get("/api/google/auth-url/")
        self.assertEqual(resp.status_code, 400)


class GoogleCallbackTests(APITestCase):
    """Troca de código por credencial (S7-01/06)."""

    def setUp(self):
        self.user = User.objects.create_user(
            username="u", email="u@t.com", password="x", perfil=User.Perfil.APS
        )
        self.client.force_authenticate(self.user)

    @override_settings(GOOGLE_CALENDAR_ENABLED=True)
    @patch("agendamento.google_views.google_calendar.trocar_codigo_por_credencial")
    def test_callback_salva_credencial(self, mock_troca):
        class FakeCred:
            token = "at"
            refresh_token = "rt"
            token_uri = "https://oauth2.googleapis.com/token"
            scopes = ["https://www.googleapis.com/auth/calendar.events"]
            expiry = None

        mock_troca.return_value = FakeCred()
        resp = self.client.post("/api/google/callback/", {"code": "abc"})
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.data["conectado"])
        self.assertTrue(GoogleCredential.objects.filter(usuario=self.user).exists())

    @override_settings(GOOGLE_CALENDAR_ENABLED=True)
    @patch("agendamento.google_views.google_calendar.trocar_codigo_por_credencial")
    def test_callback_falha_google_400(self, mock_troca):
        mock_troca.side_effect = Exception("boom")
        resp = self.client.post("/api/google/callback/", {"code": "abc"})
        self.assertEqual(resp.status_code, 400)

    @override_settings(GOOGLE_CALENDAR_ENABLED=True)
    def test_disconnect(self):
        GoogleCredential.objects.create(usuario=self.user, refresh_token="rt")
        resp = self.client.post("/api/google/disconnect/")
        self.assertFalse(resp.data["conectado"])
        self.assertFalse(GoogleCredential.objects.filter(usuario=self.user).exists())


class GoogleSyncTests(APITestCase):
    """Sincronização de evento ao agendar (S7-02/04/06)."""

    def setUp(self):
        self.ubs = Unidade.objects.create(nome="UBS A", tipo=Unidade.Tipo.APS)
        self.caps = Unidade.objects.create(nome="CAPS II", tipo=Unidade.Tipo.CAPS)
        self.aps = User.objects.create_user(
            username="aps",
            email="aps@t.com",
            password="x",
            first_name="Ana",
            last_name="P",
            perfil=User.Perfil.APS,
            unidade=self.ubs,
        )
        self.esp = User.objects.create_user(
            username="esp",
            email="esp@t.com",
            password="x",
            perfil=User.Perfil.ESPECIALIZADO,
            unidade=self.caps,
        )
        self.caso = Caso.objects.create(
            prontuario="P1",
            descricao="d",
            unidade_origem=self.ubs,
            unidade_destino=self.caps,
            criador=self.aps,
        )
        self.client.force_authenticate(self.aps)

    def _payload(self):
        return {
            "caso": self.caso.id,
            "data_hora": (timezone.now() + timedelta(days=1)).isoformat(),
            "duracao_minutos": 30,
        }

    @override_settings(GOOGLE_CALENDAR_ENABLED=True)
    @patch("agendamento.google_sync.google_calendar.criar_evento")
    def test_agendar_com_conta_conectada_cria_evento(self, mock_criar):
        GoogleCredential.objects.create(usuario=self.aps, refresh_token="rt")
        mock_criar.return_value = ("EVENT123", "https://meet.google.com/abc-def")
        resp = self.client.post("/api/reunioes/", self._payload(), format="json")
        self.assertEqual(resp.status_code, 201)
        reuniao = Reuniao.objects.get(pk=resp.data["id"])
        self.assertEqual(reuniao.google_event_id, "EVENT123")
        self.assertEqual(reuniao.link, "https://meet.google.com/abc-def")
        mock_criar.assert_called_once()

    @override_settings(GOOGLE_CALENDAR_ENABLED=True)
    @patch("agendamento.google_sync.google_calendar.criar_evento")
    def test_falha_google_nao_bloqueia_agendamento(self, mock_criar):
        GoogleCredential.objects.create(usuario=self.aps, refresh_token="rt")
        mock_criar.side_effect = Exception("api down")
        resp = self.client.post("/api/reunioes/", self._payload(), format="json")
        self.assertEqual(resp.status_code, 201)
        reuniao = Reuniao.objects.get(pk=resp.data["id"])
        self.assertEqual(reuniao.google_event_id, "")

    @override_settings(GOOGLE_CALENDAR_ENABLED=True)
    @patch("agendamento.google_sync.google_calendar.criar_evento")
    def test_sem_conta_conectada_nao_chama_google(self, mock_criar):
        resp = self.client.post("/api/reunioes/", self._payload(), format="json")
        self.assertEqual(resp.status_code, 201)
        mock_criar.assert_not_called()
