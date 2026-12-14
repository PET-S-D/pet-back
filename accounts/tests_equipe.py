from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

from accounts.models import Unidade
from casos.models import Caso

User = get_user_model()


class EquipeUnidadeTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.ubs = Unidade.objects.create(nome="UBS", tipo=Unidade.Tipo.APS)
        cls.caps = Unidade.objects.create(nome="CAPS A", tipo=Unidade.Tipo.CAPS)
        cls.caps2 = Unidade.objects.create(nome="CAPS B", tipo=Unidade.Tipo.CAPS)
        cls.aps = User.objects.create_user(
            username="a",
            email="a@t.com",
            password="x",
            perfil=User.Perfil.APS,
            unidade=cls.ubs,
        )
        cls.esp = User.objects.create_user(
            username="e",
            email="e@t.com",
            password="x",
            first_name="Rafa",
            perfil=User.Perfil.ESPECIALIZADO,
            unidade=cls.caps,
        )
        cls.esp_outra = User.objects.create_user(
            username="eo",
            email="eo@t.com",
            password="x",
            perfil=User.Perfil.ESPECIALIZADO,
            unidade=cls.caps2,
        )
        cls.gestor = User.objects.create_user(
            username="g",
            email="g@t.com",
            password="x",
            perfil=User.Perfil.GESTOR,
            unidade=cls.caps,
        )
        c = Caso.objects.create(
            prontuario="11144477735",
            descricao="d",
            unidade_origem=cls.ubs,
            unidade_destino=cls.caps,
            criador=cls.aps,
            responsavel=cls.esp,
        )
        c.estado = Caso.Estado.EM_DISCUSSAO
        c._autor = cls.esp
        c.save()

    def test_gestor_lista_equipe_com_carga(self):
        self.client.force_authenticate(self.gestor)
        data = self.client.get("/api/auth/equipe/").data
        ids = [m["id"] for m in data]
        self.assertIn(self.esp.id, ids)
        self.assertNotIn(self.esp_outra.id, ids)  # de outra unidade
        membro = next(m for m in data if m["id"] == self.esp.id)
        self.assertEqual(membro["casos_ativos"], 1)

    def test_gestor_nao_desativa_direto(self):
        # Desativação direta é só do admin; gestor precisa solicitar.
        self.client.force_authenticate(self.gestor)
        resp = self.client.patch(
            f"/api/auth/equipe/{self.esp.id}/ativo/", {"is_active": False}
        )
        self.assertEqual(resp.status_code, 403)
        self.esp.refresh_from_db()
        self.assertTrue(self.esp.is_active)

    def test_gestor_nao_gere_outra_unidade(self):
        self.client.force_authenticate(self.gestor)
        resp = self.client.patch(
            f"/api/auth/equipe/{self.esp_outra.id}/ativo/", {"is_active": False}
        )
        self.assertEqual(resp.status_code, 403)

    def test_aps_nao_acessa_equipe(self):
        self.client.force_authenticate(self.aps)
        self.assertEqual(self.client.get("/api/auth/equipe/").status_code, 403)


class EquipeCadastroTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.caps = Unidade.objects.create(nome="CAPS A", tipo=Unidade.Tipo.CAPS)
        cls.gestor = User.objects.create_user(
            username="gc",
            email="gc@t.com",
            password="x",
            perfil=User.Perfil.GESTOR,
            unidade=cls.caps,
        )

    def test_gestor_cadastro_vira_solicitacao(self):
        # Gestor não cria direto: abre solicitação de cadastro (pendente).
        from accounts.models import SolicitacaoDesativacao

        self.client.force_authenticate(self.gestor)
        resp = self.client.post(
            "/api/auth/equipe/",
            {
                "first_name": "Nova",
                "last_name": "Médica",
                "email": "nova@t.com",
                "senha": "senhaforte1",
            },
        )
        self.assertEqual(resp.status_code, 201, resp.data)
        self.assertEqual(resp.data["status"], "PENDENTE")
        self.assertEqual(resp.data["tipo"], "CADASTRO")
        self.assertFalse(User.objects.filter(email="nova@t.com").exists())
        self.assertTrue(
            SolicitacaoDesativacao.objects.filter(
                tipo="CADASTRO", status="PENDENTE"
            ).exists()
        )

    def test_admin_aprova_cadastro_cria_usuario(self):
        admin = User.objects.create_user(
            username="adc",
            email="adc@t.com",
            password="x",
            perfil=User.Perfil.ADMIN,
            is_staff=True,
            is_superuser=True,
        )
        self.client.force_authenticate(self.gestor)
        sid = self.client.post(
            "/api/auth/equipe/",
            {"first_name": "Ana", "email": "ana2@t.com", "senha": "senhaforte1"},
        ).data["id"]
        self.client.force_authenticate(admin)
        dec = self.client.post(
            f"/api/auth/solicitacoes-desativacao/{sid}/decidir/", {"acao": "aceitar"}
        )
        self.assertEqual(dec.status_code, 200, dec.data)
        novo = User.objects.get(email="ana2@t.com")
        self.assertEqual(novo.perfil, User.Perfil.ESPECIALIZADO)
        self.assertEqual(novo.unidade_id, self.caps.id)
        self.assertTrue(novo.check_password("senhaforte1"))

    def test_email_duplicado_400(self):
        User.objects.create_user(
            username="dup",
            email="dup@t.com",
            password="x",
            perfil=User.Perfil.ESPECIALIZADO,
            unidade=self.caps,
        )
        self.client.force_authenticate(self.gestor)
        resp = self.client.post(
            "/api/auth/equipe/",
            {"first_name": "X", "email": "dup@t.com", "senha": "senhaforte1"},
        )
        self.assertEqual(resp.status_code, 400)

    def test_senha_curta_400(self):
        self.client.force_authenticate(self.gestor)
        resp = self.client.post(
            "/api/auth/equipe/",
            {"first_name": "X", "email": "x2@t.com", "senha": "123"},
        )
        self.assertEqual(resp.status_code, 400)


class SolicitacaoDesativacaoTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.caps = Unidade.objects.create(nome="CAPS A", tipo=Unidade.Tipo.CAPS)
        cls.esp = User.objects.create_user(
            username="es",
            email="es@t.com",
            password="x",
            perfil=User.Perfil.ESPECIALIZADO,
            unidade=cls.caps,
        )
        cls.gestor = User.objects.create_user(
            username="gs",
            email="gs@t.com",
            password="x",
            perfil=User.Perfil.GESTOR,
            unidade=cls.caps,
        )
        cls.admin = User.objects.create_user(
            username="ad",
            email="ad@t.com",
            password="x",
            perfil=User.Perfil.ADMIN,
            is_staff=True,
            is_superuser=True,
        )

    def test_gestor_nao_desativa_direto(self):
        self.client.force_authenticate(self.gestor)
        resp = self.client.patch(
            f"/api/auth/equipe/{self.esp.id}/ativo/", {"is_active": False}
        )
        self.assertEqual(resp.status_code, 403)
        self.esp.refresh_from_db()
        self.assertTrue(self.esp.is_active)

    def test_gestor_solicita_e_admin_aceita(self):
        self.client.force_authenticate(self.gestor)
        r = self.client.post(
            "/api/auth/solicitacoes-desativacao/",
            {"usuario": self.esp.id, "motivo": "saiu da equipe"},
        )
        self.assertEqual(r.status_code, 201, r.data)
        sid = r.data["id"]
        self.esp.refresh_from_db()
        self.assertTrue(self.esp.is_active)  # ainda ativo até aprovar

        self.client.force_authenticate(self.admin)
        pend = self.client.get("/api/auth/solicitacoes-desativacao/").data
        self.assertEqual(len(pend), 1)
        dec = self.client.post(
            f"/api/auth/solicitacoes-desativacao/{sid}/decidir/", {"acao": "aceitar"}
        )
        self.assertEqual(dec.status_code, 200, dec.data)
        self.esp.refresh_from_db()
        self.assertFalse(self.esp.is_active)

    def test_admin_recusa_nao_desativa(self):
        self.client.force_authenticate(self.gestor)
        sid = self.client.post(
            "/api/auth/solicitacoes-desativacao/", {"usuario": self.esp.id}
        ).data["id"]
        self.client.force_authenticate(self.admin)
        self.client.post(
            f"/api/auth/solicitacoes-desativacao/{sid}/decidir/", {"acao": "recusar"}
        )
        self.esp.refresh_from_db()
        self.assertTrue(self.esp.is_active)

    def test_gestor_nao_decide(self):
        self.client.force_authenticate(self.gestor)
        sid = self.client.post(
            "/api/auth/solicitacoes-desativacao/", {"usuario": self.esp.id}
        ).data["id"]
        resp = self.client.post(
            f"/api/auth/solicitacoes-desativacao/{sid}/decidir/", {"acao": "aceitar"}
        )
        self.assertEqual(resp.status_code, 403)

    def test_solicitacao_duplicada_400(self):
        self.client.force_authenticate(self.gestor)
        self.client.post(
            "/api/auth/solicitacoes-desativacao/", {"usuario": self.esp.id}
        )
        r2 = self.client.post(
            "/api/auth/solicitacoes-desativacao/", {"usuario": self.esp.id}
        )
        self.assertEqual(r2.status_code, 400)


class NotificacaoDecisaoTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.caps = Unidade.objects.create(nome="CAPS A", tipo=Unidade.Tipo.CAPS)
        cls.esp = User.objects.create_user(
            username="en",
            email="en@t.com",
            password="x",
            perfil=User.Perfil.ESPECIALIZADO,
            unidade=cls.caps,
        )
        cls.gestor = User.objects.create_user(
            username="gn",
            email="gn@t.com",
            password="x",
            perfil=User.Perfil.GESTOR,
            unidade=cls.caps,
        )
        cls.admin = User.objects.create_user(
            username="an",
            email="an@t.com",
            password="x",
            perfil=User.Perfil.ADMIN,
            is_staff=True,
            is_superuser=True,
        )

    def test_decisao_notifica_gestor(self):
        from notificacoes.models import Notificacao

        self.client.force_authenticate(self.gestor)
        sid = self.client.post(
            "/api/auth/solicitacoes-desativacao/", {"usuario": self.esp.id}
        ).data["id"]
        self.client.force_authenticate(self.admin)
        self.client.post(
            f"/api/auth/solicitacoes-desativacao/{sid}/decidir/", {"acao": "aceitar"}
        )
        n = Notificacao.objects.filter(
            destinatario=self.gestor, tipo=Notificacao.Tipo.DECISAO_DESATIVACAO
        ).first()
        self.assertIsNotNone(n)
        self.assertEqual(n.payload["status"], "ACEITA")
