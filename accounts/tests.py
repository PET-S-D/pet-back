from django.urls import reverse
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
