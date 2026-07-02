from rest_framework import status
from rest_framework.test import APITestCase
from django.contrib.auth import get_user_model

User = get_user_model()


class AuthTests(APITestCase):
    def setUp(self):
        # Cria um usuário de teste
        self.user = User.objects.create_user(
            username="usuarioteste",
            email="teste@matricialmente.com",
            password="senhaforte123",
            first_name="Dr.",
            last_name="Teste",
            perfil="GESTOR",
        )
        self.login_url = "/api/auth/login/"
        self.refresh_url = "/api/auth/refresh/"
        self.me_url = "/api/auth/me/"

    def test_login_retorna_access_e_refresh(self):
        response = self.client.post(
            self.login_url,
            {"email": "teste@matricialmente.com", "password": "senhaforte123"},
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("access", response.data)
        self.assertIn("refresh", response.data)

    def test_refresh_renova_access(self):
        # Faz o login primeiro para pegar o refresh token
        login_response = self.client.post(
            self.login_url,
            {"email": "teste@matricialmente.com", "password": "senhaforte123"},
        )
        refresh_token = login_response.data["refresh"]

        # Usa o refresh token no endpoint de renovação
        response = self.client.post(self.refresh_url, {"refresh": refresh_token})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("access", response.data)

    def test_me_retorna_dados_do_usuario_autenticado(self):
        # Força a autenticação para simular um JWT válido
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self.me_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["email"], "teste@matricialmente.com")
        self.assertEqual(response.data["perfil"], "GESTOR")

    def test_me_bloqueia_usuario_nao_autenticado(self):
        # Tenta acessar sem token
        response = self.client.get(self.me_url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

class UserCRUDTests(APITestCase):
    def setUp(self):
        self.admin_user = User.objects.create_user(
            username="admin_sistema",
            email="admin@matricialmente.com",
            password="senhaforte123",
            first_name="Admin",
            last_name="Sistema",
            perfil="ADMIN",
        )
        self.aps_user = User.objects.create_user(
            username="enf_aps",
            email="aps@matricialmente.com",
            password="senhaforte123",
            first_name="Enfermeira",
            last_name="APS",
            perfil="APS",
        )
        self.users_url = "/api/users/" # Ajuste conforme o mapeamento exato do seu ROOT_URLCONF

    def test_admin_pode_acessar_crud_de_usuarios(self):
        self.client.force_authenticate(user=self.admin_user)
        response = self.client.get(self.users_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_perfil_aps_recebe_403_no_crud_de_usuarios(self):
        self.client.force_authenticate(user=self.aps_user)
        response = self.client.get(self.users_url)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_criacao_de_usuario_com_email_duplicado_retorna_erro(self):
        self.client.force_authenticate(user=self.admin_user)
        payload = {
            "username": "novo_usuario",
            "email": "aps@matricialmente.com", # Email já existe
            "first_name": "Teste",
            "last_name": "Duplicado",
            "perfil": "ESPECIALIZADO",
            "password": "senha"
        }
        response = self.client.post(self.users_url, payload)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("email", response.data)