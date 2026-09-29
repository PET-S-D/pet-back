"""Segurança: rate limiting do login (S11-03)."""

from unittest.mock import patch

from django.core.cache import cache
from rest_framework import status
from rest_framework.test import APITestCase
from rest_framework.throttling import ScopedRateThrottle

from .tests import make_user, LOGIN_URL

# THROTTLE_RATES é atributo de classe (fixado no import); ajustamos via
# patch.dict para exercitar limites baixos sem afetar as demais suítes.
_RATES = ScopedRateThrottle.THROTTLE_RATES


class LoginThrottleTests(APITestCase):
    def setUp(self):
        cache.clear()
        make_user("APS", username="brute", email="brute@test.com")

    def test_bloqueia_apos_limite(self):
        cred = {"email": "brute@test.com", "password": "errada"}
        with patch.dict(_RATES, {"login": "3/min"}):
            for _ in range(3):
                resp = self.client.post(LOGIN_URL, cred)
                self.assertIn(
                    resp.status_code,
                    (status.HTTP_401_UNAUTHORIZED, status.HTTP_400_BAD_REQUEST),
                )
            resp = self.client.post(LOGIN_URL, cred)
        self.assertEqual(resp.status_code, status.HTTP_429_TOO_MANY_REQUESTS)

    def test_login_valido_nao_barra_dentro_do_limite(self):
        with patch.dict(_RATES, {"login": "100/min"}):
            resp = self.client.post(
                LOGIN_URL, {"email": "brute@test.com", "password": "senha123"}
            )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)


class SegurancaHeadersTests(APITestCase):
    def test_headers_de_seguranca_presentes(self):
        resp = self.client.get(LOGIN_URL)
        self.assertEqual(resp["X-Content-Type-Options"], "nosniff")
        self.assertEqual(resp["X-Frame-Options"], "DENY")
