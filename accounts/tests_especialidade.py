"""Match por especialidade: unidades atendem áreas; caso requer uma área."""

from rest_framework import status
from rest_framework.test import APITestCase

from .models import Especialidade, Unidade
from .tests import make_user

ESP_URL = "/api/auth/especialidades/"
UNI_URL = "/api/auth/unidades/"


class EspecialidadeTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.humor = Especialidade.objects.create(nome="Transtornos de humor")
        cls.quimica = Especialidade.objects.create(nome="Dependência química")
        cls.caps = Unidade.objects.create(
            nome="CAPS II", tipo="CAPS", latitude="-9.65", longitude="-35.73"
        )
        cls.caps.especialidades.add(cls.humor)
        cls.ad = Unidade.objects.create(
            nome="CAPS AD", tipo="CAPS", latitude="-9.66", longitude="-35.74"
        )
        cls.ad.especialidades.add(cls.quimica)
        cls.ubs = Unidade.objects.create(
            nome="UBS", tipo="APS", latitude="-9.64", longitude="-35.72"
        )

    # ── Especialidade: leitura aberta, escrita restrita ─────────────────
    def test_lista_especialidades_autenticado(self):
        self.client.force_authenticate(make_user("APS"))
        data = self.client.get(ESP_URL).data
        self.assertEqual(data["count"], 2)

    def test_aps_nao_cria_especialidade_403(self):
        self.client.force_authenticate(make_user("APS"))
        resp = self.client.post(ESP_URL, {"nome": "Nova"}, format="json")
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_gestor_cria_especialidade(self):
        self.client.force_authenticate(make_user("GESTOR"))
        resp = self.client.post(ESP_URL, {"nome": "Infantil"}, format="json")
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)

    # ── Unidade serializa e filtra por especialidade ────────────────────
    def test_unidade_serializa_especialidades(self):
        self.client.force_authenticate(make_user("APS"))
        data = self.client.get(f"{UNI_URL}{self.caps.id}/").data
        nomes = [e["nome"] for e in data["especialidades"]]
        self.assertEqual(nomes, ["Transtornos de humor"])

    def test_filtra_unidades_por_especialidade(self):
        self.client.force_authenticate(make_user("APS"))
        data = self.client.get(UNI_URL, {"especialidade": self.quimica.id}).data
        self.assertEqual(data["count"], 1)
        self.assertEqual(data["results"][0]["nome"], "CAPS AD")

    def test_proximas_filtra_por_especialidade(self):
        self.client.force_authenticate(make_user("APS"))
        data = self.client.get(
            f"{UNI_URL}proximas/",
            {"lat": "-9.64", "lon": "-35.72", "especialidade": self.humor.id},
        ).data
        nomes = [r["nome"] for r in data["resultados"]]
        self.assertEqual(nomes, ["CAPS II"])

    # ── Escrita de especialidades na unidade (ADMIN/GESTOR) ─────────────
    def test_gestor_define_especialidades_da_unidade(self):
        self.client.force_authenticate(make_user("GESTOR"))
        resp = self.client.patch(
            f"{UNI_URL}{self.ubs.id}/",
            {"especialidades_ids": [self.humor.id, self.quimica.id]},
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.ubs.refresh_from_db()
        self.assertEqual(self.ubs.especialidades.count(), 2)
