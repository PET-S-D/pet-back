"""Healthcheck."""

from rest_framework.test import APITestCase


class HealthcheckTests(APITestCase):
    def test_healthz_ok(self):
        resp = self.client.get("/healthz/")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["status"], "ok")
        self.assertTrue(resp.json()["db"])

    def test_healthz_publico(self):
        # Sem autenticação — monitor externo precisa alcançar.
        resp = self.client.get("/healthz/")
        self.assertNotEqual(resp.status_code, 401)
