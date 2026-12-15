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


from django.core import mail  # noqa: E402
from django.test import override_settings  # noqa: E402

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

    def test_transicao_pelo_criador_notifica_especialistas(self):
        """APS respondendo complemento notifica os especialistas, não a si mesma."""
        caso = self._novo_caso()
        # Especialista leva o caso até AGUARDANDO_COMPLEMENTO.
        caso._autor = self.esp1
        caso.estado = Caso.Estado.EM_DISCUSSAO
        caso.save()
        caso._autor = self.esp1
        caso.estado = Caso.Estado.AGUARDANDO_COMPLEMENTO
        caso.save()
        Notificacao.objects.all().delete()
        # A APS criadora responde, devolvendo o caso para discussão.
        caso._autor = self.aps
        caso.estado = Caso.Estado.EM_DISCUSSAO
        caso.save()
        n = Notificacao.objects.filter(tipo=Notificacao.Tipo.TRANSICAO)
        destinatarios = set(n.values_list("destinatario_id", flat=True))
        self.assertEqual(destinatarios, {self.esp1.id, self.esp2.id})
        self.assertNotIn(self.aps.id, destinatarios)

    def test_marcar_lida_nao_afeta_outra_notificacao(self):
        """Marcar uma notificação como lida não altera a contagem de outra."""
        self._novo_caso()  # gera notificação para esp1 e esp2
        n_esp1 = Notificacao.objects.filter(destinatario=self.esp1).first()
        n_esp2 = Notificacao.objects.filter(destinatario=self.esp2).first()
        n_esp1.lida = True
        n_esp1.save()
        n_esp2.refresh_from_db()
        self.assertFalse(n_esp2.lida)
        self.assertEqual(
            Notificacao.objects.filter(destinatario=self.esp2, lida=False).count(),
            1,
        )

    def test_transicao_guarda_estado_no_payload(self):
        """A notificação gerada por transição guarda o estado novo no payload."""
        caso = self._novo_caso()
        Notificacao.objects.all().delete()
        caso._autor = self.esp1
        caso.estado = Caso.Estado.EM_DISCUSSAO
        caso.save()
        n = Notificacao.objects.filter(tipo=Notificacao.Tipo.TRANSICAO).first()
        self.assertIsNotNone(n)
        self.assertEqual(n.payload["estado"], Caso.Estado.EM_DISCUSSAO)
        self.assertEqual(n.payload["caso_id"], caso.id)


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class NotificacaoEmailTests(APITestCase):
    """Envio de e-mail para eventos críticos (S4-06)."""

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

    def setUp(self):
        # Opt-in: apenas os especialistas recebem e-mail nos casos positivos.
        User.objects.filter(pk__in=[self.esp1.pk, self.esp2.pk]).update(
            receber_emails=True
        )
        self.esp1.refresh_from_db()
        self.esp2.refresh_from_db()
        mail.outbox = []

    def _novo_caso(self):
        return Caso.objects.create(
            prontuario="P1",
            descricao="d",
            unidade_origem=self.ubs,
            unidade_destino=self.caps,
            criador=self.aps,
        )

    def test_caso_criado_envia_email_aos_especialistas_optantes(self):
        self._novo_caso()
        self.assertEqual(len(mail.outbox), 2)
        destinatarios = {addr for m in mail.outbox for addr in m.to}
        self.assertEqual(destinatarios, {self.esp1.email, self.esp2.email})
        # Corpo HTML alternativo presente com a identidade visual.
        alternativas = mail.outbox[0].alternatives
        self.assertEqual(alternativas[0][1], "text/html")
        self.assertIn("Matrici@mente", alternativas[0][0])
        # LGPD: o e-mail (canal externo) não pode conter o CPF/prontuário.
        m = mail.outbox[0]
        self.assertNotIn("P1", m.subject)
        self.assertNotIn("P1", m.body)
        self.assertNotIn("P1", alternativas[0][0])

    def test_nao_envia_email_quando_opt_out(self):
        User.objects.filter(pk__in=[self.esp1.pk, self.esp2.pk]).update(
            receber_emails=False
        )
        self._novo_caso()
        self.assertEqual(len(mail.outbox), 0)

    def test_comentario_nao_envia_email(self):
        caso = self._novo_caso()
        mail.outbox = []
        Comentario.objects.create(caso=caso, autor=self.aps, texto="Segue evolução.")
        self.assertEqual(len(mail.outbox), 0)

    def test_transicao_recusado_envia_email(self):
        caso = self._novo_caso()
        mail.outbox = []
        caso._autor = self.esp1
        caso._motivo = "Fora do escopo da unidade."
        caso.estado = Caso.Estado.RECUSADO
        caso.save()
        # esp1 é o autor (não recebe); esp2 é especialista optante e recebe.
        destinatarios = {addr for m in mail.outbox for addr in m.to}
        self.assertIn(self.esp2.email, destinatarios)
        self.assertNotIn(self.esp1.email, destinatarios)

    def test_transicao_em_discussao_nao_e_critica(self):
        caso = self._novo_caso()
        mail.outbox = []
        caso._autor = self.esp1
        caso.estado = Caso.Estado.EM_DISCUSSAO
        caso.save()
        # EM_DISCUSSAO não é estado crítico → nenhum e-mail.
        self.assertEqual(len(mail.outbox), 0)
