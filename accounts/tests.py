from rest_framework import status
from rest_framework.test import APITestCase
from django.contrib.auth import get_user_model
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
