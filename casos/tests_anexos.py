import tempfile

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from rest_framework.test import APITestCase

from accounts.models import Unidade

from .models import Anexo, Caso

User = get_user_model()

MEDIA_TMP = tempfile.mkdtemp()


@override_settings(MEDIA_ROOT=MEDIA_TMP)
class AnexoCasoTests(APITestCase):
    """Anexos de caso: upload, listagem, permissões e remoção."""

    @classmethod
    def setUpTestData(cls):
        cls.origem = Unidade.objects.create(nome="UBS Centro", tipo=Unidade.Tipo.APS)
        cls.destino = Unidade.objects.create(nome="CAPS II", tipo=Unidade.Tipo.CAPS)
        cls.aps = User.objects.create_user(
            username="aps1",
            email="aps1@test.com",
            password="x",
            perfil=User.Perfil.APS,
            unidade=cls.origem,
        )
        cls.especialista = User.objects.create_user(
            username="esp1",
            email="esp1@test.com",
            password="x",
            perfil=User.Perfil.ESPECIALIZADO,
            unidade=cls.destino,
        )
        cls.gestor = User.objects.create_user(
            username="gestor1",
            email="gestor1@test.com",
            password="x",
            perfil=User.Perfil.GESTOR,
        )
        cls.caso = Caso.objects.create(
            prontuario="PRT-ANX-1",
            descricao="Caso para teste de anexos.",
            unidade_origem=cls.origem,
            unidade_destino=cls.destino,
            criador=cls.aps,
        )

    def _url(self, anexo_id=None):
        base = f"/api/casos/{self.caso.id}/anexos/"
        return f"{base}{anexo_id}/" if anexo_id else base

    def _arquivo(self, nome="exame.pdf", conteudo=b"%PDF-1.4 teste"):
        return SimpleUploadedFile(nome, conteudo, content_type="application/pdf")

    def test_participante_envia_e_lista(self):
        self.client.force_authenticate(self.aps)
        resp = self.client.post(
            self._url(), {"arquivo": self._arquivo()}, format="multipart"
        )
        self.assertEqual(resp.status_code, 201, resp.data)
        self.assertEqual(resp.data["nome"], "exame.pdf")
        self.assertTrue(resp.data["arquivo"])
        self.assertEqual(resp.data["tamanho"], len(b"%PDF-1.4 teste"))

        lista = self.client.get(self._url())
        self.assertEqual(lista.status_code, 200)
        self.assertEqual(len(lista.data), 1)

    def test_upload_sem_arquivo_400(self):
        self.client.force_authenticate(self.aps)
        resp = self.client.post(self._url(), {}, format="multipart")
        self.assertEqual(resp.status_code, 400)
        self.assertIn("arquivo", resp.data)

    def test_gestor_ve_mas_nao_anexa(self):
        # Gestor enxerga o caso (GET ok), mas não é participante (POST 403).
        self.client.force_authenticate(self.gestor)
        self.assertEqual(self.client.get(self._url()).status_code, 200)
        resp = self.client.post(
            self._url(), {"arquivo": self._arquivo()}, format="multipart"
        )
        self.assertEqual(resp.status_code, 403)

    def test_dono_remove(self):
        anexo = Anexo.objects.create(
            caso=self.caso,
            arquivo=self._arquivo(),
            nome="exame.pdf",
            tamanho=10,
            enviado_por=self.aps,
        )
        self.client.force_authenticate(self.aps)
        resp = self.client.delete(self._url(anexo.id))
        self.assertEqual(resp.status_code, 204)
        self.assertFalse(Anexo.objects.filter(id=anexo.id).exists())

    def test_nao_dono_nao_remove(self):
        anexo = Anexo.objects.create(
            caso=self.caso,
            arquivo=self._arquivo(),
            nome="exame.pdf",
            tamanho=10,
            enviado_por=self.aps,
        )
        self.client.force_authenticate(self.especialista)
        resp = self.client.delete(self._url(anexo.id))
        self.assertEqual(resp.status_code, 403)
        self.assertTrue(Anexo.objects.filter(id=anexo.id).exists())

    def test_gestor_remove(self):
        anexo = Anexo.objects.create(
            caso=self.caso,
            arquivo=self._arquivo(),
            nome="exame.pdf",
            tamanho=10,
            enviado_por=self.aps,
        )
        self.client.force_authenticate(self.gestor)
        resp = self.client.delete(self._url(anexo.id))
        self.assertEqual(resp.status_code, 204)
