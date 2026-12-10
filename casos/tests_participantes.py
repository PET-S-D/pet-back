from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

from accounts.models import Unidade

from .models import Caso

User = get_user_model()


class ParticipantesExtraTests(APITestCase):
    """Adicionar/remover convidados na discussão do caso."""

    @classmethod
    def setUpTestData(cls):
        cls.ubs = Unidade.objects.create(nome="UBS", tipo=Unidade.Tipo.APS)
        cls.caps = Unidade.objects.create(nome="CAPS", tipo=Unidade.Tipo.CAPS)
        cls.aps = User.objects.create_user(
            username="aps",
            email="aps@t.com",
            password="x",
            perfil=User.Perfil.APS,
            unidade=cls.ubs,
        )
        cls.esp = User.objects.create_user(
            username="esp",
            email="esp@t.com",
            password="x",
            perfil=User.Perfil.ESPECIALIZADO,
            unidade=cls.caps,
        )
        # Profissional de outra unidade, sem papel natural no caso.
        cls.outro = User.objects.create_user(
            username="outro",
            email="outro@t.com",
            password="x",
            first_name="Caio",
            last_name="Souza",
            perfil=User.Perfil.ESPECIALIZADO,
            unidade=Unidade.objects.create(nome="CAPS 2", tipo=Unidade.Tipo.CAPS),
        )
        cls.caso = Caso.objects.create(
            prontuario="11144477735",
            descricao="Caso para participantes.",
            unidade_origem=cls.ubs,
            unidade_destino=cls.caps,
            criador=cls.aps,
        )

    def _url(self, uid=None):
        base = f"/api/casos/{self.caso.id}/participantes/"
        return f"{base}{uid}/" if uid else base

    def test_criador_adiciona_convidado(self):
        self.client.force_authenticate(self.aps)
        resp = self.client.post(self._url(), {"usuario": self.outro.id})
        self.assertEqual(resp.status_code, 201, resp.data)
        convidados = [c["id"] for c in resp.data["convidados"]]
        self.assertIn(self.outro.id, convidados)

    def test_convidado_passa_a_ver_e_comentar(self):
        self.caso.participantes_extra.add(self.outro)
        self.client.force_authenticate(self.outro)
        # vê o caso (fora do escopo natural dele)
        self.assertEqual(
            self.client.get(f"/api/casos/{self.caso.id}/").status_code, 200
        )
        # comenta
        resp = self.client.post(
            f"/api/casos/{self.caso.id}/comentarios/", {"texto": "ajudando"}
        )
        self.assertEqual(resp.status_code, 201, resp.data)

    def test_convidado_nao_transiciona(self):
        self.caso.participantes_extra.add(self.outro)
        self.client.force_authenticate(self.outro)
        resp = self.client.post(
            f"/api/casos/{self.caso.id}/transicao/",
            {"estado": Caso.Estado.EM_DISCUSSAO},
        )
        self.assertIn(resp.status_code, (400, 403))
        self.caso.refresh_from_db()
        self.assertEqual(self.caso.estado, Caso.Estado.ABERTO)

    def test_nao_participante_nao_adiciona(self):
        self.client.force_authenticate(self.outro)  # ainda não é participante
        resp = self.client.post(self._url(), {"usuario": self.esp.id})
        # fora do escopo: não enxerga o caso (404) nem pode gerir (403)
        self.assertIn(resp.status_code, (403, 404))

    def test_remover_convidado(self):
        self.caso.participantes_extra.add(self.outro)
        self.client.force_authenticate(self.aps)
        resp = self.client.delete(self._url(self.outro.id))
        self.assertEqual(resp.status_code, 204)
        self.assertFalse(
            self.caso.participantes_extra.filter(id=self.outro.id).exists()
        )

    def test_disponiveis_exclui_quem_ja_participa(self):
        self.client.force_authenticate(self.aps)
        data = self.client.get(
            f"/api/casos/{self.caso.id}/participantes-disponiveis/"
        ).data
        ids = [u["id"] for u in data]
        self.assertNotIn(self.aps.id, ids)  # criador
        self.assertNotIn(self.esp.id, ids)  # especialista do destino
        self.assertIn(self.outro.id, ids)


class ConvidadoNotificacaoReuniaoTests(APITestCase):
    """Ao adicionar convidado: notifica e entra em reuniões futuras."""

    @classmethod
    def setUpTestData(cls):
        cls.ubs = Unidade.objects.create(nome="UBS", tipo=Unidade.Tipo.APS)
        cls.caps = Unidade.objects.create(nome="CAPS", tipo=Unidade.Tipo.CAPS)
        cls.aps = User.objects.create_user(
            username="apsn",
            email="apsn@t.com",
            password="x",
            perfil=User.Perfil.APS,
            unidade=cls.ubs,
        )
        cls.outro = User.objects.create_user(
            username="outron",
            email="outron@t.com",
            password="x",
            first_name="Caio",
            perfil=User.Perfil.ESPECIALIZADO,
            unidade=Unidade.objects.create(nome="CAPS 3", tipo=Unidade.Tipo.CAPS),
        )
        cls.caso = Caso.objects.create(
            prontuario="22255588846",
            descricao="x",
            unidade_origem=cls.ubs,
            unidade_destino=cls.caps,
            criador=cls.aps,
        )

    def test_convidar_notifica_e_entra_na_reuniao(self):
        from datetime import timedelta

        from django.utils import timezone

        from agendamento.models import Reuniao
        from notificacoes.models import Notificacao

        reun = Reuniao.objects.create(
            caso=self.caso,
            data_hora=timezone.now() + timedelta(days=2),
            criado_por=self.aps,
        )
        self.client.force_authenticate(self.aps)
        resp = self.client.post(
            f"/api/casos/{self.caso.id}/participantes/", {"usuario": self.outro.id}
        )
        self.assertEqual(resp.status_code, 201, resp.data)
        self.assertTrue(
            Notificacao.objects.filter(
                destinatario=self.outro, tipo=Notificacao.Tipo.CONVIDADO
            ).exists()
        )
        self.assertTrue(reun.participantes.filter(id=self.outro.id).exists())


class AuditoriaAcessoTests(APITestCase):
    """Registro e consulta de acessos ao caso."""

    @classmethod
    def setUpTestData(cls):
        cls.ubs = Unidade.objects.create(nome="UBS", tipo=Unidade.Tipo.APS)
        cls.caps = Unidade.objects.create(nome="CAPS", tipo=Unidade.Tipo.CAPS)
        cls.aps = User.objects.create_user(
            username="apsa",
            email="apsa@t.com",
            password="x",
            perfil=User.Perfil.APS,
            unidade=cls.ubs,
        )
        cls.gestor = User.objects.create_user(
            username="gestora",
            email="gestora@t.com",
            password="x",
            perfil=User.Perfil.GESTOR,
        )
        cls.caso = Caso.objects.create(
            prontuario="33366699957",
            descricao="x",
            unidade_origem=cls.ubs,
            unidade_destino=cls.caps,
            criador=cls.aps,
        )

    def test_retrieve_registra_acesso_e_gestor_consulta(self):
        from .models import AcessoCaso

        self.client.force_authenticate(self.aps)
        self.client.get(f"/api/casos/{self.caso.id}/")
        self.assertTrue(
            AcessoCaso.objects.filter(caso=self.caso, usuario=self.aps).exists()
        )

        self.client.force_authenticate(self.gestor)
        resp = self.client.get(f"/api/casos/{self.caso.id}/acessos/")
        self.assertEqual(resp.status_code, 200)
        self.assertGreaterEqual(len(resp.data), 1)

    def test_aps_nao_ve_auditoria(self):
        self.client.force_authenticate(self.aps)
        resp = self.client.get(f"/api/casos/{self.caso.id}/acessos/")
        self.assertEqual(resp.status_code, 403)


class AssumirCasoTests(APITestCase):
    """Especialista do destino assume/libera a condução do caso."""

    @classmethod
    def setUpTestData(cls):
        cls.ubs = Unidade.objects.create(nome="UBS", tipo=Unidade.Tipo.APS)
        cls.caps = Unidade.objects.create(nome="CAPS", tipo=Unidade.Tipo.CAPS)
        cls.aps = User.objects.create_user(
            username="apsr",
            email="apsr@t.com",
            password="x",
            perfil=User.Perfil.APS,
            unidade=cls.ubs,
        )
        cls.esp1 = User.objects.create_user(
            username="esp1r",
            email="esp1r@t.com",
            password="x",
            first_name="Rafa",
            perfil=User.Perfil.ESPECIALIZADO,
            unidade=cls.caps,
        )
        cls.esp2 = User.objects.create_user(
            username="esp2r",
            email="esp2r@t.com",
            password="x",
            first_name="Bia",
            perfil=User.Perfil.ESPECIALIZADO,
            unidade=cls.caps,
        )
        cls.caso = Caso.objects.create(
            prontuario="11144477735",
            descricao="x",
            unidade_origem=cls.ubs,
            unidade_destino=cls.caps,
            criador=cls.aps,
        )

    def test_especialista_assume(self):
        self.client.force_authenticate(self.esp1)
        resp = self.client.post(f"/api/casos/{self.caso.id}/assumir/")
        self.assertEqual(resp.status_code, 200, resp.data)
        self.assertEqual(resp.data["responsavel"], self.esp1.id)
        self.caso.refresh_from_db()
        self.assertEqual(self.caso.responsavel_id, self.esp1.id)

    def test_aps_nao_assume(self):
        self.client.force_authenticate(self.aps)
        resp = self.client.post(f"/api/casos/{self.caso.id}/assumir/")
        self.assertEqual(resp.status_code, 403)

    def test_outro_especialista_assume_substitui(self):
        self.caso.responsavel = self.esp1
        self.caso.save()
        self.client.force_authenticate(self.esp2)
        resp = self.client.post(f"/api/casos/{self.caso.id}/assumir/")
        self.assertEqual(resp.status_code, 200)
        self.caso.refresh_from_db()
        self.assertEqual(self.caso.responsavel_id, self.esp2.id)

    def test_liberar_pelo_responsavel(self):
        self.caso.responsavel = self.esp1
        self.caso.save()
        self.client.force_authenticate(self.esp1)
        resp = self.client.post(f"/api/casos/{self.caso.id}/liberar/")
        self.assertEqual(resp.status_code, 200)
        self.caso.refresh_from_db()
        self.assertIsNone(self.caso.responsavel_id)

    def test_nao_responsavel_nao_libera(self):
        self.caso.responsavel = self.esp1
        self.caso.save()
        self.client.force_authenticate(self.esp2)
        resp = self.client.post(f"/api/casos/{self.caso.id}/liberar/")
        self.assertEqual(resp.status_code, 403)
