from asgiref.sync import async_to_sync
from channels.testing import WebsocketCommunicator
from django.contrib.auth import get_user_model
from django.test import TransactionTestCase, override_settings
from rest_framework_simplejwt.tokens import AccessToken

from accounts.models import Unidade
from casos.models import Caso, Mensagem
from core.asgi import application

User = get_user_model()

INMEM = {"default": {"BACKEND": "channels.layers.InMemoryChannelLayer"}}


@override_settings(CHANNEL_LAYERS=INMEM)
class ChatConsumerTests(TransactionTestCase):
    """Testes do WebSocket de chat (S5-02 / S5-07)."""

    def setUp(self):
        self.ubs = Unidade.objects.create(nome="UBS A", tipo=Unidade.Tipo.APS)
        self.caps = Unidade.objects.create(nome="CAPS II", tipo=Unidade.Tipo.CAPS)
        self.outra = Unidade.objects.create(nome="Amb Z", tipo=Unidade.Tipo.AMBULATORIO)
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
        self.esp_outra = User.objects.create_user(
            username="espo",
            email="espo@t.com",
            password="x",
            perfil=User.Perfil.ESPECIALIZADO,
            unidade=self.outra,
        )
        self.caso = Caso.objects.create(
            prontuario="P1",
            descricao="d",
            unidade_origem=self.ubs,
            unidade_destino=self.caps,
            criador=self.aps,
        )

    def _url(self, user):
        token = str(AccessToken.for_user(user))
        return f"/ws/casos/{self.caso.id}/chat/?token={token}"

    def test_participante_conecta_e_recebe_broadcast(self):
        async def scenario():
            c_aps = WebsocketCommunicator(application, self._url(self.aps))
            c_esp = WebsocketCommunicator(application, self._url(self.esp))
            ok1, _ = await c_aps.connect()
            ok2, _ = await c_esp.connect()
            self.assertTrue(ok1)
            self.assertTrue(ok2)
            await c_aps.send_json_to({"texto": "ola especialista"})
            resp = await c_esp.receive_json_from()
            self.assertEqual(resp["tipo"], "mensagem")
            self.assertEqual(resp["mensagem"]["texto"], "ola especialista")
            await c_aps.disconnect()
            await c_esp.disconnect()

        async_to_sync(scenario)()

    def test_nao_participante_recusado(self):
        async def scenario():
            comm = WebsocketCommunicator(application, self._url(self.esp_outra))
            connected, _ = await comm.connect()
            self.assertFalse(connected)
            await comm.disconnect()

        async_to_sync(scenario)()

    def test_sem_token_recusado(self):
        async def scenario():
            comm = WebsocketCommunicator(application, f"/ws/casos/{self.caso.id}/chat/")
            connected, _ = await comm.connect()
            self.assertFalse(connected)
            await comm.disconnect()

        async_to_sync(scenario)()

    def test_mensagem_e_persistida(self):
        async def scenario():
            comm = WebsocketCommunicator(application, self._url(self.aps))
            await comm.connect()
            await comm.send_json_to({"texto": "persistir isso"})
            await comm.receive_json_from()
            await comm.disconnect()

        async_to_sync(scenario)()
        self.assertEqual(
            Mensagem.objects.filter(caso=self.caso, texto="persistir isso").count(),
            1,
        )

    def test_evento_typing_repassado(self):
        async def scenario():
            c_aps = WebsocketCommunicator(application, self._url(self.aps))
            c_esp = WebsocketCommunicator(application, self._url(self.esp))
            await c_aps.connect()
            await c_esp.connect()
            await c_aps.send_json_to({"tipo": "typing"})
            resp = await c_esp.receive_json_from()
            self.assertEqual(resp["tipo"], "typing")
            self.assertEqual(resp["autor_id"], self.aps.id)
            # o próprio autor não recebe o eco do seu typing
            self.assertTrue(await c_aps.receive_nothing())
            await c_aps.disconnect()
            await c_esp.disconnect()

        async_to_sync(scenario)()
