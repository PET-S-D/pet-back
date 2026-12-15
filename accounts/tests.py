from rest_framework import status
from rest_framework.test import APITestCase
from django.contrib.auth import get_user_model
from .geo import haversine_km
from .models import Unidade

User = get_user_model()

USERS_URL = "/api/auth/users/"
LOGIN_URL = "/api/auth/login/"
REFRESH_URL = "/api/auth/refresh/"
ME_URL = "/api/auth/me/"


def make_user(perfil, **kwargs):
    defaults = dict(
        username=f"user_{perfil.lower()}",
        email=f"{perfil.lower()}@test.com",
        password="senha123",
        first_name="Test",
        last_name=perfil,
        perfil=perfil,
    )
    defaults.update(kwargs)
    return User.objects.create_user(**defaults)


class AuthTests(APITestCase):
    def setUp(self):
        self.user = make_user(
            "GESTOR", username="usuarioteste", email="teste@matricialmente.com"
        )
        self.login_url = LOGIN_URL
        self.refresh_url = REFRESH_URL
        self.me_url = ME_URL

    def test_login_retorna_access_e_refresh(self):
        response = self.client.post(
            self.login_url,
            {"email": "teste@matricialmente.com", "password": "senha123"},
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("access", response.data)
        self.assertIn("refresh", response.data)

    def test_refresh_renova_access(self):
        login_response = self.client.post(
            self.login_url,
            {"email": "teste@matricialmente.com", "password": "senha123"},
        )
        refresh_token = login_response.data["refresh"]
        response = self.client.post(self.refresh_url, {"refresh": refresh_token})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("access", response.data)

    def test_me_retorna_dados_do_usuario_autenticado(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self.me_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["email"], "teste@matricialmente.com")
        self.assertEqual(response.data["perfil"], "GESTOR")

    def test_me_bloqueia_usuario_nao_autenticado(self):
        response = self.client.get(self.me_url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_me_patch_altera_receber_emails(self):
        self.client.force_authenticate(user=self.user)
        resp = self.client.patch(
            self.me_url, {"receber_emails": False}, format="json"
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertFalse(resp.data["receber_emails"])
        self.user.refresh_from_db()
        self.assertFalse(self.user.receber_emails)

    def test_me_patch_nao_escala_privilegio(self):
        self.client.force_authenticate(user=self.user)
        resp = self.client.patch(
            self.me_url,
            {"perfil": "ADMIN", "is_active": True, "receber_emails": True},
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.user.refresh_from_db()
        # perfil permanece inalterado — só receber_emails é editável por si.
        self.assertEqual(self.user.perfil, "GESTOR")


class UsersPermissaoTests(APITestCase):
    """S1-03: testes de permissao no endpoint /api/auth/users/."""

    def setUp(self):
        self.admin = make_user("ADMIN", username="admin_u", email="admin@test.com")
        self.aps = make_user("APS", username="aps_u", email="aps@test.com")
        self.gestor = make_user("GESTOR", username="gestor_u", email="gestor@test.com")
        self.especializado = make_user(
            "ESPECIALIZADO", username="esp_u", email="esp@test.com"
        )

    def test_admin_pode_listar_usuarios(self):
        self.client.force_authenticate(user=self.admin)
        response = self.client.get(USERS_URL)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_aps_nao_acessa_usuarios(self):
        self.client.force_authenticate(user=self.aps)
        response = self.client.get(USERS_URL)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_gestor_nao_acessa_usuarios(self):
        self.client.force_authenticate(user=self.gestor)
        response = self.client.get(USERS_URL)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_especializado_nao_acessa_usuarios(self):
        self.client.force_authenticate(user=self.especializado)
        response = self.client.get(USERS_URL)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_anonimo_nao_acessa_usuarios(self):
        response = self.client.get(USERS_URL)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)


class UsersCrudTests(APITestCase):
    """S1-03: testes de criacao, edicao e ativacao de usuarios."""

    def setUp(self):
        self.admin = make_user(
            "ADMIN", username="admin_crud", email="admin_crud@test.com"
        )
        self.client.force_authenticate(user=self.admin)

    def test_criar_usuario(self):
        payload = {
            "username": "novo_user",
            "email": "novo@test.com",
            "first_name": "Novo",
            "last_name": "Usuario",
            "perfil": "APS",
            "password": "senha_forte_123",
        }
        response = self.client.post(USERS_URL, payload)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["email"], "novo@test.com")
        self.assertEqual(response.data["perfil"], "APS")

    def test_email_duplicado_retorna_erro(self):
        make_user("APS", username="existente", email="existente@test.com")
        payload = {
            "username": "outro",
            "email": "existente@test.com",
            "first_name": "X",
            "last_name": "Y",
            "perfil": "APS",
            "password": "senha123",
        }
        response = self.client.post(USERS_URL, payload)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_editar_perfil_usuario(self):
        user = make_user("APS", username="edit_user", email="edit@test.com")
        response = self.client.patch(f"{USERS_URL}{user.id}/", {"perfil": "GESTOR"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["perfil"], "GESTOR")

    def test_desativar_usuario(self):
        user = make_user("APS", username="desativa_user", email="desativa@test.com")
        response = self.client.patch(f"{USERS_URL}{user.id}/", {"is_active": False})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertFalse(response.data["is_active"])

    def test_filtrar_por_perfil(self):
        make_user("GESTOR", username="gestor_filtro", email="gestor_filtro@test.com")
        response = self.client.get(USERS_URL, {"perfil": "GESTOR"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        perfis = [u["perfil"] for u in response.data["results"]]
        self.assertTrue(all(p == "GESTOR" for p in perfis))

    def test_filtrar_por_status_ativo(self):
        make_user(
            "APS", username="inativo_u", email="inativo@test.com", is_active=False
        )
        response = self.client.get(USERS_URL, {"is_active": "true"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        ativos = [u["is_active"] for u in response.data["results"]]
        self.assertTrue(all(ativos))

    def test_busca_por_nome(self):
        make_user(
            "APS",
            username="busca_u",
            email="busca@test.com",
            first_name="Joana",
            last_name="Silva",
        )
        response = self.client.get(USERS_URL, {"search": "Joana"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(response.data["count"], 1)


class UnidadeTests(APITestCase):
    """S1-04: testes basicos do endpoint de unidades."""

    def setUp(self):
        self.user = make_user(
            "APS", username="aps_unidade", email="aps_unidade@test.com"
        )
        self.client.force_authenticate(user=self.user)
        Unidade.objects.create(nome="UBS Central", tipo="APS", municipio="Maceio")
        Unidade.objects.create(nome="CAPS II", tipo="CAPS", municipio="Maceio")

    def test_listar_unidades(self):
        response = self.client.get("/api/auth/unidades/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(response.data["count"], 2)

    def test_anonimo_nao_acessa_unidades(self):
        self.client.logout()
        response = self.client.get("/api/auth/unidades/")
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)


UNIDADES_URL = "/api/auth/unidades/"


class UnidadeGeoTests(APITestCase):
    """GEO-A: campos de localização, filtros e escrita restrita."""

    @classmethod
    def setUpTestData(cls):
        cls.ubs = Unidade.objects.create(
            nome="UBS Central",
            tipo="APS",
            municipio="Maceio",
            uf="AL",
            endereco="Rua A, 100 - Centro",
            maps_url="https://maps.app.goo.gl/abc123",
        )
        cls.caps = Unidade.objects.create(
            nome="CAPS II", tipo="CAPS", municipio="Arapiraca"
        )
        cls.inativa = Unidade.objects.create(
            nome="Antiga Unidade", tipo="AMBULATORIO", municipio="Maceio", ativa=False
        )

    # ── Leitura / filtros (GEO-A3) ──────────────────────────────────────
    def test_serializa_campos_geo(self):
        self.client.force_authenticate(make_user("APS"))
        data = self.client.get(f"{UNIDADES_URL}{self.ubs.id}/").data
        self.assertEqual(data["uf"], "AL")
        self.assertEqual(data["endereco"], "Rua A, 100 - Centro")
        self.assertIn("maps_url", data)
        self.assertTrue(data["ativa"])

    def test_filtro_por_tipo(self):
        self.client.force_authenticate(make_user("APS"))
        data = self.client.get(UNIDADES_URL, {"tipo": "CAPS"}).data
        self.assertEqual(data["count"], 1)
        self.assertEqual(data["results"][0]["nome"], "CAPS II")

    def test_filtro_por_municipio(self):
        self.client.force_authenticate(make_user("APS"))
        data = self.client.get(UNIDADES_URL, {"municipio": "arap"}).data
        self.assertEqual(data["count"], 1)

    def test_filtro_por_ativa(self):
        self.client.force_authenticate(make_user("APS"))
        data = self.client.get(UNIDADES_URL, {"ativa": "false"}).data
        self.assertEqual(data["count"], 1)
        self.assertEqual(data["results"][0]["nome"], "Antiga Unidade")

    def test_busca_por_endereco(self):
        self.client.force_authenticate(make_user("APS"))
        data = self.client.get(UNIDADES_URL, {"search": "Centro"}).data
        self.assertEqual(data["count"], 1)

    # ── Escrita restrita a ADMIN/GESTOR (GEO-A2) ────────────────────────
    def _payload(self, **kw):
        base = dict(nome="Nova UBS", tipo="APS", municipio="Maceio")
        base.update(kw)
        return base

    def test_aps_nao_cria_unidade_403(self):
        self.client.force_authenticate(make_user("APS"))
        resp = self.client.post(UNIDADES_URL, self._payload(), format="json")
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_gestor_cria_unidade(self):
        self.client.force_authenticate(make_user("GESTOR"))
        resp = self.client.post(UNIDADES_URL, self._payload(), format="json")
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)

    def test_admin_edita_unidade(self):
        self.client.force_authenticate(make_user("ADMIN"))
        resp = self.client.patch(
            f"{UNIDADES_URL}{self.caps.id}/",
            {"telefone": "82 99999-0000"},
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data["telefone"], "82 99999-0000")

    # ── Validação de maps_url (GEO-A2) ──────────────────────────────────
    def test_maps_url_provedor_conhecido_ok(self):
        self.client.force_authenticate(make_user("ADMIN"))
        resp = self.client.post(
            UNIDADES_URL,
            self._payload(maps_url="https://www.google.com/maps/place/x"),
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)

    def test_maps_url_dominio_invalido_400(self):
        self.client.force_authenticate(make_user("ADMIN"))
        resp = self.client.post(
            UNIDADES_URL,
            self._payload(maps_url="https://exemplo-malicioso.com/x"),
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("maps_url", resp.data)


class HaversineTests(APITestCase):
    """GEO-B1: distância entre coordenadas."""

    def test_mesmo_ponto_zero(self):
        self.assertEqual(haversine_km(-9.66, -35.73, -9.66, -35.73), 0.0)

    def test_distancia_conhecida(self):
        # Maceió <-> Recife: ~200 km em linha reta.
        d = haversine_km(-9.6498, -35.7089, -8.0476, -34.8770)
        self.assertTrue(180 < d < 220, f"esperado ~200 km, veio {d}")


class UnidadeProximasTests(APITestCase):
    """GEO-B2: unidades mais próximas da origem."""

    @classmethod
    def setUpTestData(cls):
        # Origem em Maceió (APS)
        cls.origem = Unidade.objects.create(
            nome="UBS Origem", tipo="APS", latitude="-9.6498", longitude="-35.7089"
        )
        # Perto (Maceió, CAPS) e longe (Recife, ambulatório)
        cls.perto = Unidade.objects.create(
            nome="CAPS Perto", tipo="CAPS", latitude="-9.6600", longitude="-35.7350"
        )
        cls.longe = Unidade.objects.create(
            nome="Amb Longe",
            tipo="AMBULATORIO",
            latitude="-8.0476",
            longitude="-34.8770",
        )
        cls.sem_coord = Unidade.objects.create(nome="Sem Coord", tipo="CAPS")

    def test_ordena_por_distancia_e_exclui_aps_e_sem_coord(self):
        self.client.force_authenticate(make_user("APS"))
        data = self.client.get(
            UNIDADES_URL + "proximas/", {"origem": self.origem.id}
        ).data
        nomes = [r["nome"] for r in data["resultados"]]
        # exclui a origem, a APS e a sem coordenadas; perto antes de longe
        self.assertEqual(nomes, ["CAPS Perto", "Amb Longe"])
        self.assertIn("distancia_km", data["resultados"][0])
        self.assertLess(
            data["resultados"][0]["distancia_km"],
            data["resultados"][1]["distancia_km"],
        )

    def test_filtro_por_tipo(self):
        self.client.force_authenticate(make_user("APS"))
        data = self.client.get(
            UNIDADES_URL + "proximas/", {"origem": self.origem.id, "tipo": "CAPS"}
        ).data
        self.assertEqual([r["nome"] for r in data["resultados"]], ["CAPS Perto"])

    def test_limite(self):
        self.client.force_authenticate(make_user("APS"))
        data = self.client.get(
            UNIDADES_URL + "proximas/",
            {"origem": self.origem.id, "limite": 1},
        ).data
        self.assertEqual(len(data["resultados"]), 1)

    def test_origem_sem_coordenadas_400(self):
        self.client.force_authenticate(make_user("APS"))
        resp = self.client.get(
            UNIDADES_URL + "proximas/", {"origem": self.sem_coord.id}
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_ponto_base_lat_lon(self):
        self.client.force_authenticate(make_user("APS"))
        data = self.client.get(
            UNIDADES_URL + "proximas/", {"lat": "-9.6498", "lon": "-35.7089"}
        ).data
        # sem origem: inclui todas com coordenadas exceto APS
        self.assertEqual(
            [r["nome"] for r in data["resultados"]], ["CAPS Perto", "Amb Longe"]
        )


class UnidadeExportPdfTests(APITestCase):
    """GEO-B7: exportação do diretório em PDF."""

    @classmethod
    def setUpTestData(cls):
        Unidade.objects.create(nome="UBS Central", tipo="APS", municipio="Maceio")

    def test_export_pdf(self):
        self.client.force_authenticate(make_user("APS"))
        resp = self.client.get(UNIDADES_URL + "export-pdf/")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp["Content-Type"], "application/pdf")
        self.assertTrue(resp.content.startswith(b"%PDF"))
