from datetime import timedelta, timezone as dt_timezone

from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework.test import APITestCase

from accounts.models import Unidade
from casos.models import Caso

from .models import Reuniao

User = get_user_model()


class ReuniaoAPITests(APITestCase):
    """Testes do CRUD de reuniões (S6-01)."""

    URL = "/api/reunioes/"

    @classmethod
    def setUpTestData(cls):
        cls.ubs = Unidade.objects.create(nome="UBS A", tipo=Unidade.Tipo.APS)
        cls.caps = Unidade.objects.create(nome="CAPS II", tipo=Unidade.Tipo.CAPS)
        cls.outra = Unidade.objects.create(nome="Amb Z", tipo=Unidade.Tipo.AMBULATORIO)
        cls.aps = User.objects.create_user(
            username="aps",
            email="aps@t.com",
            password="x",
            first_name="Ana",
            last_name="P",
            perfil=User.Perfil.APS,
            unidade=cls.ubs,
        )
        cls.esp = User.objects.create_user(
            username="esp",
            email="esp@t.com",
            password="x",
            first_name="Rafa",
            last_name="M",
            perfil=User.Perfil.ESPECIALIZADO,
            unidade=cls.caps,
        )
        cls.esp_outra = User.objects.create_user(
            username="espo",
            email="espo@t.com",
            password="x",
            perfil=User.Perfil.ESPECIALIZADO,
            unidade=cls.outra,
        )
        cls.caso = Caso.objects.create(
            prontuario="P1",
            descricao="d",
            unidade_origem=cls.ubs,
            unidade_destino=cls.caps,
            criador=cls.aps,
        )

    def _amanha(self, hora=10):
        base = timezone.now() + timedelta(days=1)
        return base.replace(hour=hora, minute=0, second=0, microsecond=0)

    def _payload(self, **kwargs):
        data = dict(
            caso=self.caso.id,
            data_hora=self._amanha().isoformat(),
            duracao_minutos=30,
            link="https://meet.example.com/abc",
            participantes=[self.aps.id, self.esp.id],
        )
        data.update(kwargs)
        return data

    def test_participante_agenda_reuniao(self):
        self.client.force_authenticate(self.aps)
        resp = self.client.post(self.URL, self._payload(), format="json")
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(resp.data["criado_por"], self.aps.id)

    def test_nao_participante_do_caso_403(self):
        self.client.force_authenticate(self.esp_outra)
        resp = self.client.post(self.URL, self._payload(), format="json")
        self.assertEqual(resp.status_code, 403)

    def test_agendar_notifica_participantes(self):
        from notificacoes.models import Notificacao

        self.client.force_authenticate(self.aps)
        resp = self.client.post(self.URL, self._payload(), format="json")
        self.assertEqual(resp.status_code, 201)
        qs = Notificacao.objects.filter(tipo=Notificacao.Tipo.REUNIAO_AGENDADA)
        # notifica os participantes, menos quem agendou (aps)
        destinatarios = set(qs.values_list("destinatario", flat=True))
        self.assertIn(self.esp.id, destinatarios)
        self.assertNotIn(self.aps.id, destinatarios)

    def test_nao_agenda_no_passado(self):
        self.client.force_authenticate(self.aps)
        ontem = (timezone.now() - timedelta(days=1)).isoformat()
        resp = self.client.post(
            self.URL, self._payload(data_hora=ontem), format="json"
        )
        self.assertEqual(resp.status_code, 400)
        self.assertIn("data_hora", resp.data)

    def test_cancelar_notifica_participantes(self):
        from notificacoes.models import Notificacao

        r = Reuniao.objects.create(
            caso=self.caso, data_hora=self._amanha(), criado_por=self.aps
        )
        r.participantes.set([self.aps, self.esp])
        self.client.force_authenticate(self.aps)
        resp = self.client.delete(f"{self.URL}{r.id}/")
        self.assertEqual(resp.status_code, 204)
        qs = Notificacao.objects.filter(tipo=Notificacao.Tipo.REUNIAO_CANCELADA)
        destinatarios = set(qs.values_list("destinatario", flat=True))
        self.assertIn(self.esp.id, destinatarios)
        self.assertNotIn(self.aps.id, destinatarios)

    def test_export_ics(self):
        r = Reuniao.objects.create(
            caso=self.caso,
            data_hora=self._amanha(),
            duracao_minutos=45,
            pauta="Discutir conduta",
            criado_por=self.aps,
        )
        r.participantes.set([self.aps, self.esp])
        self.client.force_authenticate(self.aps)
        resp = self.client.get(f"{self.URL}{r.id}/ics/")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("text/calendar", resp["Content-Type"])
        corpo = resp.content.decode("utf-8")
        self.assertIn("BEGIN:VEVENT", corpo)
        self.assertIn(f"UID:reuniao-{r.id}@matriciamente", corpo)
        self.assertIn("Discutir conduta", corpo)
        self.assertIn("DTSTAMP:", corpo)  # obrigatório (RFC 5545)
        # DTSTART em UTC correto (data_hora convertida, sufixo Z).
        esperado = r.data_hora.astimezone(dt_timezone.utc).strftime(
            "%Y%m%dT%H%M%SZ"
        )
        self.assertIn(f"DTSTART:{esperado}", corpo)
        # LGPD: o prontuário/CPF não deve ir para o calendário externo.
        self.assertNotIn(self.caso.prontuario, corpo)

    def test_ics_so_participante(self):
        r = Reuniao.objects.create(
            caso=self.caso, data_hora=self._amanha(), criado_por=self.aps
        )
        r.participantes.set([self.aps])
        self.client.force_authenticate(self.esp_outra)
        resp = self.client.get(f"{self.URL}{r.id}/ics/")
        self.assertEqual(resp.status_code, 404)

    def test_anonimo_401(self):
        resp = self.client.post(self.URL, self._payload(), format="json")
        self.assertEqual(resp.status_code, 401)

    def test_conflito_de_horario_400(self):
        self.client.force_authenticate(self.aps)
        self.client.post(self.URL, self._payload(), format="json")
        # segunda reunião do mesmo participante no mesmo horário
        resp = self.client.post(self.URL, self._payload(), format="json")
        self.assertEqual(resp.status_code, 400)

    def test_sem_conflito_em_horario_diferente(self):
        self.client.force_authenticate(self.aps)
        self.client.post(self.URL, self._payload(), format="json")
        resp = self.client.post(
            self.URL,
            self._payload(data_hora=self._amanha(hora=14).isoformat()),
            format="json",
        )
        self.assertEqual(resp.status_code, 201)

    def test_lista_apenas_reunioes_do_usuario(self):
        # aps agenda com esp; esp_outra não deve ver
        self.client.force_authenticate(self.aps)
        self.client.post(self.URL, self._payload(), format="json")
        self.client.force_authenticate(self.esp)
        resp = self.client.get(self.URL)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["count"], 1)
        self.client.force_authenticate(self.esp_outra)
        resp2 = self.client.get(self.URL)
        self.assertEqual(resp2.data["count"], 0)

    def test_filtro_por_caso(self):
        self.client.force_authenticate(self.aps)
        self.client.post(self.URL, self._payload(), format="json")
        resp = self.client.get(self.URL, {"caso": self.caso.id})
        self.assertEqual(resp.data["count"], 1)

    def test_online_exige_link(self):
        self.client.force_authenticate(self.aps)
        resp = self.client.post(
            self.URL, self._payload(link="", modalidade="ONLINE"), format="json"
        )
        self.assertEqual(resp.status_code, 400)
        self.assertIn("link", resp.data)

    def test_presencial_exige_endereco(self):
        self.client.force_authenticate(self.aps)
        resp = self.client.post(
            self.URL,
            self._payload(modalidade="PRESENCIAL", link="", endereco=""),
            format="json",
        )
        self.assertEqual(resp.status_code, 400)
        self.assertIn("endereco", resp.data)

    def test_presencial_com_endereco_ok(self):
        self.client.force_authenticate(self.aps)
        resp = self.client.post(
            self.URL,
            self._payload(
                modalidade="PRESENCIAL",
                link="",
                endereco="Rua X, 100 - Centro",
                data_hora=self._amanha(hora=16).isoformat(),
            ),
            format="json",
        )
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(resp.data["modalidade"], "PRESENCIAL")
        self.assertEqual(resp.data["endereco"], "Rua X, 100 - Centro")

    def test_criador_entra_como_participante(self):
        self.client.force_authenticate(self.aps)
        resp = self.client.post(
            self.URL,
            self._payload(participantes=[self.esp.id]),
            format="json",
        )
        self.assertEqual(resp.status_code, 201)
        reuniao = Reuniao.objects.get(pk=resp.data["id"])
        self.assertIn(self.aps, reuniao.participantes.all())


class ReuniaoTransicaoTests(APITestCase):
    """Ao agendar, o caso vai para AGUARDANDO_REUNIAO (S6-02)."""

    URL = "/api/reunioes/"

    @classmethod
    def setUpTestData(cls):
        cls.ubs = Unidade.objects.create(nome="UBS A", tipo=Unidade.Tipo.APS)
        cls.caps = Unidade.objects.create(nome="CAPS II", tipo=Unidade.Tipo.CAPS)
        cls.aps = User.objects.create_user(
            username="aps",
            email="aps@t.com",
            password="x",
            first_name="Ana",
            last_name="P",
            perfil=User.Perfil.APS,
            unidade=cls.ubs,
        )
        cls.esp = User.objects.create_user(
            username="esp",
            email="esp@t.com",
            password="x",
            first_name="Rafa",
            last_name="M",
            perfil=User.Perfil.ESPECIALIZADO,
            unidade=cls.caps,
        )

    def _caso(self, estado=None):
        caso = Caso.objects.create(
            prontuario="P1",
            descricao="d",
            unidade_origem=self.ubs,
            unidade_destino=self.caps,
            criador=self.aps,
        )
        if estado:
            caso._autor = self.esp
            caso.estado = estado
            caso.save()
        return caso

    def _payload(self, caso):
        return dict(
            caso=caso.id,
            data_hora=(timezone.now() + timedelta(days=1)).isoformat(),
            duracao_minutos=30,
            link="https://meet.example.com/abc",
            participantes=[self.aps.id, self.esp.id],
        )

    def test_agendar_em_discussao_vai_para_aguardando_reuniao(self):
        caso = self._caso(estado=Caso.Estado.EM_DISCUSSAO)
        self.client.force_authenticate(self.esp)
        resp = self.client.post(self.URL, self._payload(caso), format="json")
        self.assertEqual(resp.status_code, 201)
        caso.refresh_from_db()
        self.assertEqual(caso.estado, Caso.Estado.AGUARDANDO_REUNIAO)

    def test_transicao_e_auditada(self):
        caso = self._caso(estado=Caso.Estado.EM_DISCUSSAO)
        self.client.force_authenticate(self.esp)
        self.client.post(self.URL, self._payload(caso), format="json")
        h = caso.historico.last()
        self.assertEqual(h.estado_novo, Caso.Estado.AGUARDANDO_REUNIAO)
        self.assertEqual(h.autor, self.esp)
        self.assertIn("Reunião agendada", h.motivo)

    def test_agendar_em_aberto_nao_muda_estado(self):
        caso = self._caso()  # ABERTO
        self.client.force_authenticate(self.aps)
        resp = self.client.post(self.URL, self._payload(caso), format="json")
        self.assertEqual(resp.status_code, 201)
        caso.refresh_from_db()
        self.assertEqual(caso.estado, Caso.Estado.ABERTO)


class ReuniaoParticipantesAutoTests(APITestCase):
    """Participantes vêm do caso quando não informados (S6-04 enablement)."""

    URL = "/api/reunioes/"

    @classmethod
    def setUpTestData(cls):
        cls.ubs = Unidade.objects.create(nome="UBS A", tipo=Unidade.Tipo.APS)
        cls.caps = Unidade.objects.create(nome="CAPS II", tipo=Unidade.Tipo.CAPS)
        cls.aps = User.objects.create_user(
            username="aps",
            email="aps@t.com",
            password="x",
            first_name="Ana",
            last_name="P",
            perfil=User.Perfil.APS,
            unidade=cls.ubs,
        )
        cls.esp = User.objects.create_user(
            username="esp",
            email="esp@t.com",
            password="x",
            first_name="Rafa",
            last_name="M",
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

    def test_agendar_sem_participantes_usa_time_do_caso(self):
        self.client.force_authenticate(self.aps)
        resp = self.client.post(
            self.URL,
            {
                "caso": self.caso.id,
                "data_hora": (timezone.now() + timedelta(days=1)).isoformat(),
                "duracao_minutos": 30,
                "link": "https://meet.example.com/abc",
            },
            format="json",
        )
        self.assertEqual(resp.status_code, 201)
        reuniao = Reuniao.objects.get(pk=resp.data["id"])
        ids = set(reuniao.participantes.values_list("id", flat=True))
        self.assertEqual(ids, {self.aps.id, self.esp.id})


from django.core import mail  # noqa: E402
from django.test import override_settings  # noqa: E402

from agendamento.tasks import verificar_lembretes  # noqa: E402
from notificacoes.models import Notificacao  # noqa: E402


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class LembreteTaskTests(APITestCase):
    """Tarefa de lembrete de reunião (S6-06 / S6-08)."""

    @classmethod
    def setUpTestData(cls):
        cls.ubs = Unidade.objects.create(nome="UBS A", tipo=Unidade.Tipo.APS)
        cls.caps = Unidade.objects.create(nome="CAPS II", tipo=Unidade.Tipo.CAPS)
        cls.aps = User.objects.create_user(
            username="aps",
            email="aps@t.com",
            password="x",
            first_name="Ana",
            last_name="P",
            perfil=User.Perfil.APS,
            unidade=cls.ubs,
            receber_emails=True,
        )
        cls.esp = User.objects.create_user(
            username="esp",
            email="esp@t.com",
            password="x",
            first_name="Rafa",
            last_name="M",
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

    def _reuniao(self, horas):
        r = Reuniao.objects.create(
            caso=self.caso,
            data_hora=timezone.now() + timedelta(hours=horas),
            duracao_minutos=30,
            criado_por=self.aps,
        )
        r.participantes.add(self.aps, self.esp)
        return r

    def test_lembrete_24h_gera_notificacao_e_email(self):
        r = self._reuniao(horas=20)  # dentro da janela de 24h
        verificar_lembretes()
        # notificacao para os 2 participantes
        n = Notificacao.objects.filter(tipo=Notificacao.Tipo.LEMBRETE_REUNIAO)
        self.assertEqual(n.count(), 2)
        # email apenas para quem opta (aps)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("aps@t.com", mail.outbox[0].to)
        # LGPD: o e-mail (canal externo) não pode conter o CPF/prontuário.
        self.assertNotIn(self.caso.prontuario, mail.outbox[0].body)
        r.refresh_from_db()
        self.assertTrue(r.lembrete_24h_enviado)

    def test_nao_repete_lembrete(self):
        self._reuniao(horas=20)
        verificar_lembretes()
        Notificacao.objects.all().delete()
        mail.outbox.clear()
        verificar_lembretes()  # segunda passada
        self.assertEqual(Notificacao.objects.count(), 0)
        self.assertEqual(len(mail.outbox), 0)

    def test_reuniao_distante_nao_gera_lembrete_24h(self):
        self._reuniao(horas=40)  # fora da janela de 24h
        verificar_lembretes()
        self.assertEqual(
            Notificacao.objects.filter(tipo=Notificacao.Tipo.LEMBRETE_REUNIAO).count(),
            0,
        )

    def test_lembrete_1h(self):
        r = self._reuniao(horas=0.5)  # dentro de 1h
        verificar_lembretes()
        r.refresh_from_db()
        self.assertTrue(r.lembrete_1h_enviado)
        # tambem entrou na janela de 24h
        self.assertTrue(r.lembrete_24h_enviado)
