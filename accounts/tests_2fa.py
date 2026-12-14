"""2FA (TOTP) para admin/gestor (S11-03)."""

from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

from accounts import totp

User = get_user_model()


class TotpUtilTests(APITestCase):
    def test_verifica_codigo_valido(self):
        secret = totp.gerar_secret()
        agora = totp._hotp(secret, int(__import__("time").time() // totp.PASSO))
        self.assertTrue(totp.verificar(secret, agora))
        self.assertFalse(totp.verificar(secret, "000000"))
        self.assertFalse(totp.verificar(secret, ""))


class DoisFatoresFluxoTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_user(
            username="adm",
            email="adm@t.com",
            password="segredo123",
            perfil=User.Perfil.ADMIN,
            is_staff=True,
            is_superuser=True,
        )
        cls.aps = User.objects.create_user(
            username="aps",
            email="aps@t.com",
            password="segredo123",
            perfil=User.Perfil.APS,
        )

    def _codigo(self, user):
        import time

        return totp._hotp(user.otp_secret, int(time.time() // totp.PASSO))

    def test_aps_nao_pode_configurar(self):
        self.client.force_authenticate(self.aps)
        resp = self.client.post("/api/auth/2fa/setup/")
        self.assertEqual(resp.status_code, 403)

    def test_setup_confirma_e_login_exige_codigo(self):
        self.client.force_authenticate(self.admin)
        setup = self.client.post("/api/auth/2fa/setup/")
        self.assertEqual(setup.status_code, 200)
        self.assertIn("otpauth_uri", setup.data)
        self.admin.refresh_from_db()
        self.assertFalse(self.admin.otp_enabled)

        conf = self.client.post(
            "/api/auth/2fa/confirm/", {"codigo": self._codigo(self.admin)}
        )
        self.assertEqual(conf.status_code, 200, conf.data)
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.otp_enabled)

        # Login sem código: 400 sinalizando otp_required.
        self.client.force_authenticate(None)
        sem = self.client.post(
            "/api/auth/login/", {"email": "adm@t.com", "password": "segredo123"}
        )
        self.assertEqual(sem.status_code, 400)
        self.assertIn("otp_required", sem.data)

        # Login com código válido: 200 + tokens.
        com = self.client.post(
            "/api/auth/login/",
            {
                "email": "adm@t.com",
                "password": "segredo123",
                "otp": self._codigo(self.admin),
            },
        )
        self.assertEqual(com.status_code, 200, com.data)
        self.assertIn("access", com.data)

    def test_login_normal_sem_2fa(self):
        resp = self.client.post(
            "/api/auth/login/", {"email": "aps@t.com", "password": "segredo123"}
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn("access", resp.data)

    def test_disable_exige_codigo(self):
        self.client.force_authenticate(self.admin)
        self.client.post("/api/auth/2fa/setup/")
        self.admin.refresh_from_db()
        self.client.post("/api/auth/2fa/confirm/", {"codigo": self._codigo(self.admin)})
        ruim = self.client.post("/api/auth/2fa/disable/", {"codigo": "000000"})
        self.assertEqual(ruim.status_code, 400)
        ok = self.client.post(
            "/api/auth/2fa/disable/", {"codigo": self._codigo(self.admin)}
        )
        self.assertEqual(ok.status_code, 200)
        self.admin.refresh_from_db()
        self.assertFalse(self.admin.otp_enabled)
