from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

from .models import Notificacao

User = get_user_model()


class NotificacaoAPITests(APITestCase):
    """Testes de GET/PATCH /api/notificacoes/ (S4-01)."""

    URL = "/api/notificacoes/"

    @classmethod
    def setUpTestData(cls):
        cls.ana = User.objects.create_user(
            username="ana", email="ana@test.com", password="x", perfil=User.Perfil.APS
        )
        cls.bia = User.objects.create_user(
            username="bia", email="bia@test.com", password="x", perfil=User.Perfil.APS
        )

    def setUp(self):
        self.n1 = Notificacao.objects.create(
            destinatario=self.ana,
            tipo=Notificacao.Tipo.CASO_CRIADO,
            payload={"caso_id": 1},
        )
        self.n2 = Notificacao.objects.create(
            destinatario=self.ana,
            tipo=Notificacao.Tipo.COMENTARIO,
            payload={"caso_id": 1},
            lida=True,
        )
        self.n_bia = Notificacao.objects.create(
            destinatario=self.bia, tipo=Notificacao.Tipo.CASO_CRIADO
        )

    def test_lista_apenas_do_usuario(self):
        self.client.force_authenticate(self.ana)
        resp = self.client.get(self.URL)
        self.assertEqual(resp.status_code, 200)
        ids = {n["id"] for n in resp.data["results"]}
        self.assertEqual(ids, {self.n1.id, self.n2.id})

    def test_resposta_paginada(self):
        self.client.force_authenticate(self.ana)
        resp = self.client.get(self.URL)
        for key in ("count", "next", "previous", "results"):
            self.assertIn(key, resp.data)

    def test_filtro_nao_lidas(self):
        self.client.force_authenticate(self.ana)
        resp = self.client.get(self.URL, {"lida": "false"})
        ids = {n["id"] for n in resp.data["results"]}
        self.assertEqual(ids, {self.n1.id})

    def test_marcar_como_lida(self):
        self.client.force_authenticate(self.ana)
        resp = self.client.patch(f"{self.URL}{self.n1.id}/", {"lida": True})
        self.assertEqual(resp.status_code, 200)
        self.n1.refresh_from_db()
        self.assertTrue(self.n1.lida)

    def test_nao_altera_notificacao_de_outro_usuario_404(self):
        self.client.force_authenticate(self.ana)
        resp = self.client.patch(f"{self.URL}{self.n_bia.id}/", {"lida": True})
        self.assertEqual(resp.status_code, 404)

    def test_marcar_todas_lidas(self):
        self.client.force_authenticate(self.ana)
        resp = self.client.post(f"{self.URL}marcar-todas-lidas/")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["atualizadas"], 1)
        self.assertFalse(
            Notificacao.objects.filter(destinatario=self.ana, lida=False).exists()
        )

    def test_anonimo_401(self):
        resp = self.client.get(self.URL)
        self.assertEqual(resp.status_code, 401)

    def test_tipo_e_payload_sao_readonly_no_patch(self):
        self.client.force_authenticate(self.ana)
        resp = self.client.patch(
            f"{self.URL}{self.n1.id}/",
            {"tipo": Notificacao.Tipo.TRANSICAO, "payload": {"x": 9}, "lida": True},
            format="json",
        )
        self.assertEqual(resp.status_code, 200)
        self.n1.refresh_from_db()
        self.assertEqual(self.n1.tipo, Notificacao.Tipo.CASO_CRIADO)
        self.assertEqual(self.n1.payload, {"caso_id": 1})


from accounts.models import Unidade  # noqa: E402
from casos.models import Caso, Comentario  # noqa: E402


class NotificacaoSignalTests(APITestCase):
    """Geração automática de notificações em eventos de caso (S4-02)."""

    @classmethod
    def setUpTestData(cls):
        cls.ubs = Unidade.objects.create(nome="UBS A", tipo=Unidade.Tipo.APS)
        cls.caps = Unidade.objects.create(nome="CAPS II", tipo=Unidade.Tipo.CAPS)
        cls.aps = User.objects.create_user(
            username="aps",
            email="aps@test.com",
            password="x",
            first_name="Ana",
            last_name="P",
            perfil=User.Perfil.APS,
            unidade=cls.ubs,
        )
        cls.esp1 = User.objects.create_user(
            username="esp1",
            email="esp1@test.com",
            password="x",
            perfil=User.Perfil.ESPECIALIZADO,
            unidade=cls.caps,
        )
        cls.esp2 = User.objects.create_user(
            username="esp2",
            email="esp2@test.com",
            password="x",
            perfil=User.Perfil.ESPECIALIZADO,
            unidade=cls.caps,
        )

    def _novo_caso(self):
        return Caso.objects.create(
            prontuario="P1",
            descricao="d",
            unidade_origem=self.ubs,
            unidade_destino=self.caps,
            criador=self.aps,
        )

    def test_criacao_notifica_especialistas_do_destino(self):
        self._novo_caso()
        tipos = Notificacao.objects.filter(tipo=Notificacao.Tipo.CASO_CRIADO)
        destinatarios = set(tipos.values_list("destinatario_id", flat=True))
        self.assertEqual(destinatarios, {self.esp1.id, self.esp2.id})

    def test_criacao_nao_notifica_o_criador(self):
        self._novo_caso()
        self.assertFalse(Notificacao.objects.filter(destinatario=self.aps).exists())

    def test_payload_tem_caso_id(self):
        caso = self._novo_caso()
        n = Notificacao.objects.filter(destinatario=self.esp1).first()
        self.assertEqual(n.payload["caso_id"], caso.id)
        self.assertEqual(n.payload["prontuario"], "P1")

    def test_transicao_do_especialista_notifica_criador(self):
        caso = self._novo_caso()
        Notificacao.objects.all().delete()
        caso._autor = self.esp1
        caso.estado = Caso.Estado.EM_DISCUSSAO
        caso.save()
        n = Notificacao.objects.filter(tipo=Notificacao.Tipo.TRANSICAO)
        destinatarios = set(n.values_list("destinatario_id", flat=True))
        # criador + esp2 (o autor esp1 nao recebe)
        self.assertIn(self.aps.id, destinatarios)
        self.assertNotIn(self.esp1.id, destinatarios)

    def test_comentario_notifica_participantes_menos_autor(self):
        caso = self._novo_caso()
        Notificacao.objects.all().delete()
        Comentario.objects.create(caso=caso, autor=self.aps, texto="Segue evolução.")
        n = Notificacao.objects.filter(tipo=Notificacao.Tipo.COMENTARIO)
        destinatarios = set(n.values_list("destinatario_id", flat=True))
        self.assertEqual(destinatarios, {self.esp1.id, self.esp2.id})
        self.assertNotIn(self.aps.id, destinatarios)
