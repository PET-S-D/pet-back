"""Área de cobertura: território (serviços de referência) + mapa + abrangência."""

import tempfile
from io import BytesIO

from django.test import override_settings
from rest_framework import status
from rest_framework.test import APITestCase

from .models import Territorio, Unidade
from .tests import make_user

_TMP_MEDIA = tempfile.mkdtemp()

TERR_URL = "/api/auth/territorios/"
UNI_URL = "/api/auth/unidades/"


def _png():
    """Gera um PNG mínimo em memória para o upload."""
    from PIL import Image

    buf = BytesIO()
    Image.new("RGB", (4, 4), "white").save(buf, format="PNG")
    buf.seek(0)
    buf.name = "mapa.png"
    return buf


class CoberturaTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.terr = Territorio.objects.create(
            nome="Benedito Bentes", servicos_referencia="UPA; CAPS; CRAS..."
        )
        cls.usf = Unidade.objects.create(
            nome="USF Carla Nogueira",
            tipo="APS",
            territorio=cls.terr,
            area_abrangencia="Bairro X, ruas A e B",
        )

    def test_territorio_leitura_aberta(self):
        self.client.force_authenticate(make_user("APS"))
        data = self.client.get(TERR_URL).data
        self.assertEqual(data["count"], 1)
        self.assertEqual(data["results"][0]["nome"], "Benedito Bentes")

    def test_aps_nao_cria_territorio_403(self):
        self.client.force_authenticate(make_user("APS"))
        resp = self.client.post(TERR_URL, {"nome": "Outro"}, format="json")
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_unidade_serializa_cobertura(self):
        self.client.force_authenticate(make_user("APS"))
        data = self.client.get(f"{UNI_URL}{self.usf.id}/").data
        self.assertEqual(data["territorio_detail"]["nome"], "Benedito Bentes")
        self.assertIn("UPA", data["territorio_detail"]["servicos_referencia"])
        self.assertEqual(data["area_abrangencia"], "Bairro X, ruas A e B")
        self.assertIsNone(data["mapa_cobertura"])

    @override_settings(MEDIA_ROOT=_TMP_MEDIA)
    def test_upload_mapa_cobertura(self):
        self.client.force_authenticate(make_user("GESTOR"))
        resp = self.client.post(
            f"{UNI_URL}{self.usf.id}/mapa-cobertura/",
            {"mapa": _png()},
            format="multipart",
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertIsNotNone(resp.data["mapa_cobertura"])
        self.usf.refresh_from_db()
        self.assertTrue(self.usf.mapa_cobertura)

    def test_upload_sem_arquivo_400(self):
        self.client.force_authenticate(make_user("GESTOR"))
        resp = self.client.post(
            f"{UNI_URL}{self.usf.id}/mapa-cobertura/", {}, format="multipart"
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_gestor_define_territorio_da_unidade(self):
        self.client.force_authenticate(make_user("GESTOR"))
        nova = Territorio.objects.create(nome="Outro território")
        resp = self.client.patch(
            f"{UNI_URL}{self.usf.id}/",
            {"territorio": nova.id, "area_abrangencia": "Nova área"},
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.usf.refresh_from_db()
        self.assertEqual(self.usf.territorio_id, nova.id)
