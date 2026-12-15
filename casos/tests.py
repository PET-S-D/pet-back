from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APITestCase

from accounts.models import Unidade

from .models import Caso

User = get_user_model()


class CasoModelTests(TestCase):
    """Testes de sanidade do modelo Caso (S2-01)."""

    @classmethod
    def setUpTestData(cls):
        cls.origem = Unidade.objects.create(nome="UBS Centro", tipo=Unidade.Tipo.APS)
        cls.destino = Unidade.objects.create(nome="CAPS II", tipo=Unidade.Tipo.CAPS)
        cls.aps = User.objects.create_user(
            username="aps1",
            email="aps1@test.com",
            password="x",
            first_name="Ana",
            last_name="Paula",
            perfil=User.Perfil.APS,
            unidade=cls.origem,
        )

    def _novo_caso(self, **kwargs):
        defaults = dict(
            prontuario="PRT-001",
            descricao="Paciente com quadro de ansiedade para discussão.",
            unidade_origem=self.origem,
            unidade_destino=self.destino,
            criador=self.aps,
        )
        defaults.update(kwargs)
        return Caso.objects.create(**defaults)

    def test_estado_inicial_default_aberto(self):
        caso = self._novo_caso()
        self.assertEqual(caso.estado, Caso.Estado.ABERTO)

    def test_timestamps_preenchidos(self):
        caso = self._novo_caso()
        self.assertIsNotNone(caso.created_at)
        self.assertIsNotNone(caso.updated_at)

    def test_str_inclui_id_e_estado(self):
        caso = self._novo_caso()
        self.assertIn(f"#{caso.pk}", str(caso))
        self.assertIn("Aberto", str(caso))

    def test_seis_estados_disponiveis(self):
        self.assertEqual(len(Caso.Estado.choices), 6)

    def test_related_names_das_fks(self):
        caso = self._novo_caso()
        self.assertIn(caso, self.origem.casos_originados.all())
        self.assertIn(caso, self.destino.casos_recebidos.all())
        self.assertIn(caso, self.aps.casos_criados.all())

    def test_ordenacao_mais_recente_primeiro(self):
        c1 = self._novo_caso(prontuario="PRT-A")
        c2 = self._novo_caso(prontuario="PRT-B")
        casos = list(Caso.objects.all())
        self.assertEqual(casos[0], c2)
        self.assertEqual(casos[1], c1)


class CasoCreateTests(APITestCase):
    """Testes do endpoint POST /api/casos/ (S2-02)."""

    URL = "/api/casos/"

    @classmethod
    def setUpTestData(cls):
        cls.ubs = Unidade.objects.create(nome="UBS Centro", tipo=Unidade.Tipo.APS)
        cls.caps = Unidade.objects.create(nome="CAPS II", tipo=Unidade.Tipo.CAPS)

        cls.aps = User.objects.create_user(
            username="aps1",
            email="aps1@test.com",
            password="x",
            first_name="Ana",
            last_name="Paula",
            perfil=User.Perfil.APS,
            unidade=cls.ubs,
        )
        cls.aps_sem_unidade = User.objects.create_user(
            username="aps2",
            email="aps2@test.com",
            password="x",
            first_name="Bia",
            last_name="Souza",
            perfil=User.Perfil.APS,
        )
        cls.especialista = User.objects.create_user(
            username="esp1",
            email="esp1@test.com",
            password="x",
            first_name="Caio",
            last_name="Lima",
            perfil=User.Perfil.ESPECIALIZADO,
            unidade=cls.caps,
        )

    def _payload(self, **kwargs):
        data = dict(
            prontuario="111.444.777-35",  # CPF válido (aceita máscara)
            descricao="Paciente para discussão.",
            unidade_destino=self.caps.id,
        )
        data.update(kwargs)
        return data

    def test_aps_cria_caso_com_sucesso(self):
        self.client.force_authenticate(self.aps)
        resp = self.client.post(self.URL, self._payload())
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(resp.data["estado"], Caso.Estado.ABERTO)
        self.assertEqual(resp.data["criador"], self.aps.id)
        self.assertEqual(resp.data["unidade_origem"], self.ubs.id)
        self.assertEqual(resp.data["unidade_destino"], self.caps.id)

    def test_estado_e_criador_do_payload_sao_ignorados(self):
        self.client.force_authenticate(self.aps)
        resp = self.client.post(
            self.URL,
            self._payload(
                estado=Caso.Estado.ENCERRADO,
                criador=self.especialista.id,
                unidade_origem=self.caps.id,
            ),
        )
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(resp.data["estado"], Caso.Estado.ABERTO)
        self.assertEqual(resp.data["criador"], self.aps.id)
        self.assertEqual(resp.data["unidade_origem"], self.ubs.id)

    def test_destino_nao_especializado_retorna_400(self):
        self.client.force_authenticate(self.aps)
        resp = self.client.post(self.URL, self._payload(unidade_destino=self.ubs.id))
        self.assertEqual(resp.status_code, 400)
        self.assertIn("unidade_destino", resp.data)

    def test_aps_sem_unidade_retorna_400(self):
        self.client.force_authenticate(self.aps_sem_unidade)
        resp = self.client.post(self.URL, self._payload())
        self.assertEqual(resp.status_code, 400)
        self.assertIn("unidade_origem", resp.data)

    def test_especialista_nao_pode_criar_403(self):
        self.client.force_authenticate(self.especialista)
        resp = self.client.post(self.URL, self._payload())
        self.assertEqual(resp.status_code, 403)

    def test_anonimo_nao_pode_criar_401(self):
        resp = self.client.post(self.URL, self._payload())
        self.assertEqual(resp.status_code, 401)

    def test_campos_obrigatorios_faltando_retorna_400(self):
        self.client.force_authenticate(self.aps)
        resp = self.client.post(self.URL, {"prontuario": "PRT-X"})
        self.assertEqual(resp.status_code, 400)
        self.assertIn("descricao", resp.data)
        self.assertIn("unidade_destino", resp.data)


class CasoListTests(APITestCase):
    """Testes do endpoint GET /api/casos/ (S2-03)."""

    URL = "/api/casos/"

    @classmethod
    def setUpTestData(cls):
        cls.ubs_a = Unidade.objects.create(nome="UBS A", tipo=Unidade.Tipo.APS)
        cls.ubs_b = Unidade.objects.create(nome="UBS B", tipo=Unidade.Tipo.APS)
        cls.caps = Unidade.objects.create(nome="CAPS II", tipo=Unidade.Tipo.CAPS)
        cls.ambul = Unidade.objects.create(
            nome="Ambulatório X", tipo=Unidade.Tipo.AMBULATORIO
        )

        cls.aps_a = User.objects.create_user(
            username="apsa",
            email="apsa@test.com",
            password="x",
            perfil=User.Perfil.APS,
            unidade=cls.ubs_a,
        )
        cls.aps_b = User.objects.create_user(
            username="apsb",
            email="apsb@test.com",
            password="x",
            perfil=User.Perfil.APS,
            unidade=cls.ubs_b,
        )
        cls.esp_caps = User.objects.create_user(
            username="espcaps",
            email="espcaps@test.com",
            password="x",
            perfil=User.Perfil.ESPECIALIZADO,
            unidade=cls.caps,
        )
        cls.gestor = User.objects.create_user(
            username="gestor",
            email="gestor@test.com",
            password="x",
            perfil=User.Perfil.GESTOR,
        )

        # aps_a -> caps (2 casos, estados diferentes); aps_b -> ambul (1 caso)
        cls.caso1 = Caso.objects.create(
            prontuario="P1",
            descricao="d",
            unidade_origem=cls.ubs_a,
            unidade_destino=cls.caps,
            criador=cls.aps_a,
        )
        cls.caso2 = Caso.objects.create(
            prontuario="P2",
            descricao="d",
            unidade_origem=cls.ubs_a,
            unidade_destino=cls.caps,
            criador=cls.aps_a,
            estado=Caso.Estado.EM_DISCUSSAO,
        )
        cls.caso3 = Caso.objects.create(
            prontuario="P3",
            descricao="d",
            unidade_origem=cls.ubs_b,
            unidade_destino=cls.ambul,
            criador=cls.aps_b,
        )

    def _ids(self, resp):
        return {c["id"] for c in resp.data["results"]}

    def test_anonimo_401(self):
        resp = self.client.get(self.URL)
        self.assertEqual(resp.status_code, 401)

    def test_resposta_paginada(self):
        self.client.force_authenticate(self.gestor)
        resp = self.client.get(self.URL)
        self.assertEqual(resp.status_code, 200)
        for key in ("count", "next", "previous", "results"):
            self.assertIn(key, resp.data)

    def test_aps_ve_so_seus_casos(self):
        self.client.force_authenticate(self.aps_a)
        resp = self.client.get(self.URL)
        self.assertEqual(self._ids(resp), {self.caso1.id, self.caso2.id})

    def test_especialista_ve_so_casos_destinados_sua_unidade(self):
        self.client.force_authenticate(self.esp_caps)
        resp = self.client.get(self.URL)
        self.assertEqual(self._ids(resp), {self.caso1.id, self.caso2.id})

    def test_gestor_ve_todos(self):
        self.client.force_authenticate(self.gestor)
        resp = self.client.get(self.URL)
        self.assertEqual(self._ids(resp), {self.caso1.id, self.caso2.id, self.caso3.id})

    def test_filtro_por_estado(self):
        self.client.force_authenticate(self.gestor)
        resp = self.client.get(self.URL, {"estado": Caso.Estado.EM_DISCUSSAO})
        self.assertEqual(self._ids(resp), {self.caso2.id})

    def test_filtro_ativos_exclui_finalizados(self):
        Caso.objects.filter(pk=self.caso3.id).update(estado=Caso.Estado.ENCERRADO)
        self.client.force_authenticate(self.gestor)
        resp = self.client.get(self.URL, {"ativos": "true"})
        self.assertEqual(self._ids(resp), {self.caso1.id, self.caso2.id})

    def test_gestor_unidade_ve_ativos_so_da_sua_unidade(self):
        gestor_caps = User.objects.create_user(
            username="gcaps",
            email="gcaps@test.com",
            password="x",
            perfil=User.Perfil.GESTOR,
            unidade=self.caps,
        )
        self.client.force_authenticate(gestor_caps)
        resp = self.client.get(self.URL, {"ativos": "true"})
        # caso3 é de outra unidade (ambul); fica fora do escopo do gestor.
        self.assertEqual(self._ids(resp), {self.caso1.id, self.caso2.id})

    def test_filtro_por_unidade(self):
        self.client.force_authenticate(self.gestor)
        resp = self.client.get(self.URL, {"unidade": self.ambul.id})
        self.assertEqual(self._ids(resp), {self.caso3.id})

    def test_filtro_por_desfecho(self):
        Caso.objects.filter(pk=self.caso1.id).update(
            estado=Caso.Estado.ENCERRADO, desfecho=Caso.Desfecho.RESOLVIDO_APS
        )
        self.client.force_authenticate(self.gestor)
        resp = self.client.get(self.URL, {"desfecho": Caso.Desfecho.RESOLVIDO_APS})
        self.assertEqual(self._ids(resp), {self.caso1.id})

    def test_filtro_por_data_fim_no_passado_retorna_vazio(self):
        self.client.force_authenticate(self.gestor)
        resp = self.client.get(self.URL, {"data_fim": "2000-01-01"})
        self.assertEqual(self._ids(resp), set())

    def test_serializer_inclui_campos_de_detalhe(self):
        self.client.force_authenticate(self.aps_a)
        resp = self.client.get(self.URL)
        caso = resp.data["results"][0]
        for key in (
            "unidade_origem_detail",
            "unidade_destino_detail",
            "criador_nome",
            "estado_display",
        ):
            self.assertIn(key, caso)


class CasoRetrieveTests(APITestCase):
    """Testes do endpoint GET /api/casos/{id}/ (S2-07)."""

    @classmethod
    def setUpTestData(cls):
        cls.ubs = Unidade.objects.create(nome="UBS A", tipo=Unidade.Tipo.APS)
        cls.caps = Unidade.objects.create(nome="CAPS II", tipo=Unidade.Tipo.CAPS)
        cls.outra = Unidade.objects.create(
            nome="Ambulatório Z", tipo=Unidade.Tipo.AMBULATORIO
        )

        cls.aps = User.objects.create_user(
            username="apsa",
            email="apsa@test.com",
            password="x",
            perfil=User.Perfil.APS,
            unidade=cls.ubs,
        )
        cls.esp_caps = User.objects.create_user(
            username="espcaps",
            email="espcaps@test.com",
            password="x",
            perfil=User.Perfil.ESPECIALIZADO,
            unidade=cls.caps,
        )
        cls.esp_outra = User.objects.create_user(
            username="espoutra",
            email="espoutra@test.com",
            password="x",
            perfil=User.Perfil.ESPECIALIZADO,
            unidade=cls.outra,
        )
        cls.gestor = User.objects.create_user(
            username="gestor",
            email="gestor@test.com",
            password="x",
            perfil=User.Perfil.GESTOR,
        )
        cls.caso = Caso.objects.create(
            prontuario="P1",
            descricao="d",
            unidade_origem=cls.ubs,
            unidade_destino=cls.caps,
            criador=cls.aps,
        )

    def _url(self, pk):
        return f"/api/casos/{pk}/"

    def test_criador_acessa_detalhe(self):
        self.client.force_authenticate(self.aps)
        resp = self.client.get(self._url(self.caso.id))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["id"], self.caso.id)

    def test_detalhe_inclui_timeline_historico(self):
        self.client.force_authenticate(self.aps)
        resp = self.client.get(self._url(self.caso.id))
        self.assertIn("historico", resp.data)
        self.assertEqual(len(resp.data["historico"]), 1)
        entrada = resp.data["historico"][0]
        self.assertEqual(entrada["estado_novo"], Caso.Estado.ABERTO)
        self.assertEqual(entrada["estado_anterior"], "")

    def test_especialista_do_destino_acessa(self):
        self.client.force_authenticate(self.esp_caps)
        resp = self.client.get(self._url(self.caso.id))
        self.assertEqual(resp.status_code, 200)

    def test_gestor_acessa(self):
        self.client.force_authenticate(self.gestor)
        resp = self.client.get(self._url(self.caso.id))
        self.assertEqual(resp.status_code, 200)

    def test_fora_de_escopo_retorna_404(self):
        # especialista de outra unidade não enxerga o caso
        self.client.force_authenticate(self.esp_outra)
        resp = self.client.get(self._url(self.caso.id))
        self.assertEqual(resp.status_code, 404)

    def test_anonimo_401(self):
        resp = self.client.get(self._url(self.caso.id))
        self.assertEqual(resp.status_code, 401)


class CasoHistoricoTests(TestCase):
    """Auditoria automática via signals (S2-04)."""

    @classmethod
    def setUpTestData(cls):
        cls.ubs = Unidade.objects.create(nome="UBS Centro", tipo=Unidade.Tipo.APS)
        cls.caps = Unidade.objects.create(nome="CAPS II", tipo=Unidade.Tipo.CAPS)
        cls.aps = User.objects.create_user(
            username="aps1",
            email="aps1@test.com",
            password="x",
            perfil=User.Perfil.APS,
            unidade=cls.ubs,
        )
        cls.esp = User.objects.create_user(
            username="esp1",
            email="esp1@test.com",
            password="x",
            perfil=User.Perfil.ESPECIALIZADO,
            unidade=cls.caps,
        )

    def _novo_caso(self):
        return Caso.objects.create(
            prontuario="P1",
            descricao="d",
            unidade_origem=self.ubs,
            unidade_destino=self.caps,
            criador=self.aps,
        )

    def test_abertura_gera_historico_inicial(self):
        caso = self._novo_caso()
        historico = caso.historico.all()
        self.assertEqual(historico.count(), 1)
        h = historico.first()
        self.assertEqual(h.estado_anterior, "")
        self.assertEqual(h.estado_novo, Caso.Estado.ABERTO)

    def test_autor_da_abertura_e_o_criador(self):
        caso = self._novo_caso()
        self.assertEqual(caso.historico.first().autor, self.aps)

    def test_mudanca_de_estado_gera_novo_historico(self):
        caso = self._novo_caso()
        caso.estado = Caso.Estado.EM_DISCUSSAO
        caso._autor = self.esp
        caso.save()
        self.assertEqual(caso.historico.count(), 2)
        h = caso.historico.last()
        self.assertEqual(h.estado_anterior, Caso.Estado.ABERTO)
        self.assertEqual(h.estado_novo, Caso.Estado.EM_DISCUSSAO)
        self.assertEqual(h.autor, self.esp)

    def test_save_sem_mudar_estado_nao_gera_historico(self):
        caso = self._novo_caso()
        caso.descricao = "descrição editada"
        caso.save()
        self.assertEqual(caso.historico.count(), 1)

    def test_historico_ordenado_por_data(self):
        caso = self._novo_caso()
        caso.estado = Caso.Estado.EM_DISCUSSAO
        caso.save()
        caso.estado = Caso.Estado.ENCERRADO
        caso.save()
        estados = list(caso.historico.values_list("estado_novo", flat=True))
        self.assertEqual(
            estados,
            [
                Caso.Estado.ABERTO,
                Caso.Estado.EM_DISCUSSAO,
                Caso.Estado.ENCERRADO,
            ],
        )

    def test_criar_via_api_registra_historico(self):
        from rest_framework.test import APIClient

        client = APIClient()
        client.force_authenticate(self.aps)
        resp = client.post(
            "/api/casos/",
            {
                "prontuario": "222.555.888-46",
                "descricao": "via api",
                "unidade_destino": self.caps.id,
            },
        )
        self.assertEqual(resp.status_code, 201)
        caso = Caso.objects.get(pk=resp.data["id"])
        self.assertEqual(caso.historico.count(), 1)
        self.assertEqual(caso.historico.first().autor, self.aps)


class CasoTransicaoTests(APITestCase):
    """Testes do endpoint POST /api/casos/{id}/transicao/ (S3-01)."""

    @classmethod
    def setUpTestData(cls):
        cls.ubs = Unidade.objects.create(nome="UBS A", tipo=Unidade.Tipo.APS)
        cls.caps = Unidade.objects.create(nome="CAPS II", tipo=Unidade.Tipo.CAPS)
        cls.outra = Unidade.objects.create(
            nome="Ambulatório Z", tipo=Unidade.Tipo.AMBULATORIO
        )
        cls.aps = User.objects.create_user(
            username="apsa",
            email="apsa@test.com",
            password="x",
            perfil=User.Perfil.APS,
            unidade=cls.ubs,
        )
        cls.esp = User.objects.create_user(
            username="esp",
            email="esp@test.com",
            password="x",
            perfil=User.Perfil.ESPECIALIZADO,
            unidade=cls.caps,
        )
        cls.esp_outra = User.objects.create_user(
            username="espoutra",
            email="espoutra@test.com",
            password="x",
            perfil=User.Perfil.ESPECIALIZADO,
            unidade=cls.outra,
        )
        cls.gestor = User.objects.create_user(
            username="gestor",
            email="gestor@test.com",
            password="x",
            perfil=User.Perfil.GESTOR,
        )

    def setUp(self):
        self.caso = Caso.objects.create(
            prontuario="P1",
            descricao="d",
            unidade_origem=self.ubs,
            unidade_destino=self.caps,
            criador=self.aps,
        )

    def _url(self, pk=None):
        return f"/api/casos/{pk or self.caso.id}/transicao/"

    def test_especialista_inicia_discussao(self):
        self.client.force_authenticate(self.esp)
        resp = self.client.post(self._url(), {"estado": "EM_DISCUSSAO"})
        self.assertEqual(resp.status_code, 200)
        self.caso.refresh_from_db()
        self.assertEqual(self.caso.estado, Caso.Estado.EM_DISCUSSAO)

    def test_transicao_gera_historico_com_autor(self):
        self.client.force_authenticate(self.esp)
        self.client.post(self._url(), {"estado": "EM_DISCUSSAO"})
        h = self.caso.historico.last()
        self.assertEqual(h.estado_anterior, Caso.Estado.ABERTO)
        self.assertEqual(h.estado_novo, Caso.Estado.EM_DISCUSSAO)
        self.assertEqual(h.autor, self.esp)

    def test_transicao_invalida_para_o_estado_atual_403(self):
        # ABERTO -> ENCERRADO não é permitido diretamente
        self.client.force_authenticate(self.esp)
        resp = self.client.post(self._url(), {"estado": "ENCERRADO"})
        self.assertEqual(resp.status_code, 403)
        self.caso.refresh_from_db()
        self.assertEqual(self.caso.estado, Caso.Estado.ABERTO)

    def test_perfil_sem_papel_no_caso_403(self):
        # gestor vê o caso (escopo total) mas não tem papel para transicionar
        self.client.force_authenticate(self.gestor)
        resp = self.client.post(self._url(), {"estado": "EM_DISCUSSAO"})
        self.assertEqual(resp.status_code, 403)

    def test_especialista_de_outra_unidade_404(self):
        self.client.force_authenticate(self.esp_outra)
        resp = self.client.post(self._url(), {"estado": "EM_DISCUSSAO"})
        self.assertEqual(resp.status_code, 404)

    def test_anonimo_401(self):
        resp = self.client.post(self._url(), {"estado": "EM_DISCUSSAO"})
        self.assertEqual(resp.status_code, 401)

    def test_estado_invalido_400(self):
        self.client.force_authenticate(self.esp)
        resp = self.client.post(self._url(), {"estado": "NAO_EXISTE"})
        self.assertEqual(resp.status_code, 400)

    def test_recusar_exige_motivo(self):
        self.client.force_authenticate(self.esp)
        resp = self.client.post(self._url(), {"estado": "RECUSADO"})
        self.assertEqual(resp.status_code, 400)
        self.assertIn("motivo", resp.data)

    def test_recusar_com_motivo_ok_e_auditado(self):
        self.client.force_authenticate(self.esp)
        resp = self.client.post(
            self._url(), {"estado": "RECUSADO", "motivo": "Fora do escopo do CAPS."}
        )
        self.assertEqual(resp.status_code, 200)
        h = self.caso.historico.last()
        self.assertEqual(h.estado_novo, Caso.Estado.RECUSADO)
        self.assertEqual(h.motivo, "Fora do escopo do CAPS.")

    def test_solicitar_complemento_exige_motivo(self):
        self.caso.estado = Caso.Estado.EM_DISCUSSAO
        self.caso.save()
        self.client.force_authenticate(self.esp)
        resp = self.client.post(self._url(), {"estado": "AGUARDANDO_COMPLEMENTO"})
        self.assertEqual(resp.status_code, 400)

    def test_criador_responde_complemento(self):
        # ESP pede complemento; APS devolve para discussão
        self.caso.estado = Caso.Estado.AGUARDANDO_COMPLEMENTO
        self.caso.save()
        self.client.force_authenticate(self.aps)
        resp = self.client.post(self._url(), {"estado": "EM_DISCUSSAO"})
        self.assertEqual(resp.status_code, 200)
        self.caso.refresh_from_db()
        self.assertEqual(self.caso.estado, Caso.Estado.EM_DISCUSSAO)

    def test_criador_nao_inicia_discussao_403(self):
        self.client.force_authenticate(self.aps)
        resp = self.client.post(self._url(), {"estado": "EM_DISCUSSAO"})
        self.assertEqual(resp.status_code, 403)


class CasoComentarioTests(APITestCase):
    """Testes de GET/POST /api/casos/{id}/comentarios/ (S3-02)."""

    @classmethod
    def setUpTestData(cls):
        cls.ubs = Unidade.objects.create(nome="UBS A", tipo=Unidade.Tipo.APS)
        cls.caps = Unidade.objects.create(nome="CAPS II", tipo=Unidade.Tipo.CAPS)
        cls.outra = Unidade.objects.create(
            nome="Ambulatório Z", tipo=Unidade.Tipo.AMBULATORIO
        )
        cls.aps = User.objects.create_user(
            username="apsa",
            email="apsa@test.com",
            password="x",
            first_name="Ana",
            last_name="P",
            perfil=User.Perfil.APS,
            unidade=cls.ubs,
        )
        cls.esp = User.objects.create_user(
            username="esp",
            email="esp@test.com",
            password="x",
            perfil=User.Perfil.ESPECIALIZADO,
            unidade=cls.caps,
        )
        cls.esp_outra = User.objects.create_user(
            username="espoutra",
            email="espoutra@test.com",
            password="x",
            perfil=User.Perfil.ESPECIALIZADO,
            unidade=cls.outra,
        )
        cls.gestor = User.objects.create_user(
            username="gestor",
            email="gestor@test.com",
            password="x",
            perfil=User.Perfil.GESTOR,
        )
        cls.caso = Caso.objects.create(
            prontuario="P1",
            descricao="d",
            unidade_origem=cls.ubs,
            unidade_destino=cls.caps,
            criador=cls.aps,
        )

    def _url(self):
        return f"/api/casos/{self.caso.id}/comentarios/"

    def test_criador_comenta(self):
        self.client.force_authenticate(self.aps)
        resp = self.client.post(self._url(), {"texto": "Segue evolução."})
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(resp.data["autor"], self.aps.id)

    def test_especialista_comenta(self):
        self.client.force_authenticate(self.esp)
        resp = self.client.post(self._url(), {"texto": "Sugiro conduta X."})
        self.assertEqual(resp.status_code, 201)

    def test_gestor_sem_papel_nao_comenta_403(self):
        self.client.force_authenticate(self.gestor)
        resp = self.client.post(self._url(), {"texto": "oi"})
        self.assertEqual(resp.status_code, 403)

    def test_especialista_de_outra_unidade_404(self):
        self.client.force_authenticate(self.esp_outra)
        resp = self.client.post(self._url(), {"texto": "oi"})
        self.assertEqual(resp.status_code, 404)

    def test_texto_vazio_400(self):
        self.client.force_authenticate(self.aps)
        resp = self.client.post(self._url(), {"texto": "   "})
        self.assertEqual(resp.status_code, 400)

    def test_anonimo_401(self):
        resp = self.client.post(self._url(), {"texto": "oi"})
        self.assertEqual(resp.status_code, 401)

    def test_lista_comentarios_em_ordem(self):
        self.client.force_authenticate(self.aps)
        self.client.post(self._url(), {"texto": "primeiro"})
        self.client.force_authenticate(self.esp)
        self.client.post(self._url(), {"texto": "segundo"})
        resp = self.client.get(self._url())
        self.assertEqual(resp.status_code, 200)
        textos = [c["texto"] for c in resp.data]
        self.assertEqual(textos, ["primeiro", "segundo"])

    def test_gestor_le_comentarios(self):
        self.client.force_authenticate(self.aps)
        self.client.post(self._url(), {"texto": "oi"})
        self.client.force_authenticate(self.gestor)
        resp = self.client.get(self._url())
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(resp.data), 1)


class CasoTransicaoAuditoriaTests(APITestCase):
    """Auditoria do fluxo completo de discussão via transições (S3-08)."""

    @classmethod
    def setUpTestData(cls):
        cls.ubs = Unidade.objects.create(nome="UBS A", tipo=Unidade.Tipo.APS)
        cls.caps = Unidade.objects.create(nome="CAPS II", tipo=Unidade.Tipo.CAPS)
        cls.aps = User.objects.create_user(
            username="apsa",
            email="apsa@test.com",
            password="x",
            first_name="Ana",
            last_name="P",
            perfil=User.Perfil.APS,
            unidade=cls.ubs,
        )
        cls.esp = User.objects.create_user(
            username="esp",
            email="esp@test.com",
            password="x",
            first_name="Rafael",
            last_name="M",
            perfil=User.Perfil.ESPECIALIZADO,
            unidade=cls.caps,
        )

    def setUp(self):
        self.caso = Caso.objects.create(
            prontuario="P1",
            descricao="d",
            unidade_origem=self.ubs,
            unidade_destino=self.caps,
            criador=self.aps,
        )

    def _transicao(self, user, estado, motivo="", parecer=""):
        self.client.force_authenticate(user)
        corpo = {"estado": estado, "motivo": motivo, "parecer": parecer}
        if estado == "ENCERRADO":
            corpo["desfecho"] = "RESOLVIDO_APS"
        return self.client.post(f"/api/casos/{self.caso.id}/transicao/", corpo)

    def test_fluxo_completo_gera_trilha_de_auditoria(self):
        # abertura já criou 1 registro
        self.assertEqual(self.caso.historico.count(), 1)

        self.assertEqual(self._transicao(self.esp, "EM_DISCUSSAO").status_code, 200)
        self.assertEqual(
            self._transicao(
                self.esp, "AGUARDANDO_COMPLEMENTO", "Enviar exames."
            ).status_code,
            200,
        )
        self.assertEqual(self._transicao(self.aps, "EM_DISCUSSAO").status_code, 200)
        self.assertEqual(
            self._transicao(
                self.esp, "ENCERRADO", parecer="Parecer final do caso."
            ).status_code,
            200,
        )

        historico = list(self.caso.historico.all())
        self.assertEqual(len(historico), 5)

        estados = [h.estado_novo for h in historico]
        self.assertEqual(
            estados,
            [
                Caso.Estado.ABERTO,
                Caso.Estado.EM_DISCUSSAO,
                Caso.Estado.AGUARDANDO_COMPLEMENTO,
                Caso.Estado.EM_DISCUSSAO,
                Caso.Estado.ENCERRADO,
            ],
        )
        # autores: abertura pela APS, discussão/complemento/encerramento pelo ESP,
        # e a devolução do complemento pela APS
        autores = [h.autor for h in historico]
        self.assertEqual(autores, [self.aps, self.esp, self.esp, self.aps, self.esp])
        # motivo registrado apenas na solicitação de complemento
        self.assertEqual(historico[2].motivo, "Enviar exames.")
        self.assertEqual(historico[1].motivo, "")

    def test_transicao_negada_nao_altera_auditoria(self):
        antes = self.caso.historico.count()
        # ABERTO -> ENCERRADO não é permitido
        resp = self._transicao(self.esp, "ENCERRADO")
        self.assertEqual(resp.status_code, 403)
        self.assertEqual(self.caso.historico.count(), antes)
        self.caso.refresh_from_db()
        self.assertEqual(self.caso.estado, Caso.Estado.ABERTO)


class CasoMensagemTests(APITestCase):
    """Testes de GET/POST /api/casos/{id}/mensagens/ (S5-01)."""

    @classmethod
    def setUpTestData(cls):
        cls.ubs = Unidade.objects.create(nome="UBS A", tipo=Unidade.Tipo.APS)
        cls.caps = Unidade.objects.create(nome="CAPS II", tipo=Unidade.Tipo.CAPS)
        cls.outra = Unidade.objects.create(
            nome="Ambulatório Z", tipo=Unidade.Tipo.AMBULATORIO
        )
        cls.aps = User.objects.create_user(
            username="apsa",
            email="apsa@test.com",
            password="x",
            first_name="Ana",
            last_name="P",
            perfil=User.Perfil.APS,
            unidade=cls.ubs,
        )
        cls.esp = User.objects.create_user(
            username="esp",
            email="esp@test.com",
            password="x",
            perfil=User.Perfil.ESPECIALIZADO,
            unidade=cls.caps,
        )
        cls.esp_outra = User.objects.create_user(
            username="espoutra",
            email="espoutra@test.com",
            password="x",
            perfil=User.Perfil.ESPECIALIZADO,
            unidade=cls.outra,
        )
        cls.gestor = User.objects.create_user(
            username="gestor",
            email="gestor@test.com",
            password="x",
            perfil=User.Perfil.GESTOR,
        )
        cls.caso = Caso.objects.create(
            prontuario="P1",
            descricao="d",
            unidade_origem=cls.ubs,
            unidade_destino=cls.caps,
            criador=cls.aps,
        )

    def _url(self):
        return f"/api/casos/{self.caso.id}/mensagens/"

    def test_participante_envia_mensagem(self):
        self.client.force_authenticate(self.aps)
        resp = self.client.post(self._url(), {"texto": "Olá, tudo bem?"})
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(resp.data["autor"], self.aps.id)

    def test_autor_ja_marcado_como_lida(self):
        self.client.force_authenticate(self.esp)
        resp = self.client.post(self._url(), {"texto": "Bom dia."})
        self.assertIn(self.esp.id, resp.data["lida_por"])

    def test_nao_participante_403(self):
        self.client.force_authenticate(self.gestor)
        resp = self.client.get(self._url())
        self.assertEqual(resp.status_code, 403)

    def test_fora_de_escopo_404(self):
        self.client.force_authenticate(self.esp_outra)
        resp = self.client.get(self._url())
        self.assertEqual(resp.status_code, 404)

    def test_texto_vazio_400(self):
        self.client.force_authenticate(self.aps)
        resp = self.client.post(self._url(), {"texto": "   "})
        self.assertEqual(resp.status_code, 400)

    def test_anonimo_401(self):
        resp = self.client.get(self._url())
        self.assertEqual(resp.status_code, 401)

    def test_lista_em_ordem_cronologica(self):
        self.client.force_authenticate(self.aps)
        self.client.post(self._url(), {"texto": "primeira"})
        self.client.force_authenticate(self.esp)
        self.client.post(self._url(), {"texto": "segunda"})
        resp = self.client.get(self._url())
        self.assertEqual([m["texto"] for m in resp.data], ["primeira", "segunda"])

    def test_marcar_lidas(self):
        # aps envia 2 mensagens; esp marca como lidas
        self.client.force_authenticate(self.aps)
        self.client.post(self._url(), {"texto": "m1"})
        self.client.post(self._url(), {"texto": "m2"})
        self.client.force_authenticate(self.esp)
        resp = self.client.post(f"{self._url()}marcar-lidas/")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["marcadas"], 2)
        # segunda chamada nao marca nada (ja lidas)
        resp2 = self.client.post(f"{self._url()}marcar-lidas/")
        self.assertEqual(resp2.data["marcadas"], 0)


class CasoEncerramentoTests(APITestCase):
    """Encerramento formal com parecer obrigatorio (S8-01)."""

    @classmethod
    def setUpTestData(cls):
        cls.ubs = Unidade.objects.create(nome="UBS A", tipo=Unidade.Tipo.APS)
        cls.caps = Unidade.objects.create(nome="CAPS II", tipo=Unidade.Tipo.CAPS)
        cls.aps = User.objects.create_user(
            username="aps",
            email="aps@t.com",
            password="x",
            perfil=User.Perfil.APS,
            unidade=cls.ubs,
        )
        cls.esp = User.objects.create_user(
            username="esp",
            email="esp@t.com",
            password="x",
            perfil=User.Perfil.ESPECIALIZADO,
            unidade=cls.caps,
        )

    def setUp(self):
        self.caso = Caso.objects.create(
            prontuario="P1",
            descricao="d",
            unidade_origem=self.ubs,
            unidade_destino=self.caps,
            criador=self.aps,
        )
        self.caso._autor = self.esp
        self.caso.estado = Caso.Estado.EM_DISCUSSAO
        self.caso.save()

    def _url(self):
        return f"/api/casos/{self.caso.id}/transicao/"

    def test_encerrar_sem_parecer_400(self):
        self.client.force_authenticate(self.esp)
        resp = self.client.post(self._url(), {"estado": "ENCERRADO"})
        self.assertEqual(resp.status_code, 400)
        self.assertIn("parecer", resp.data)

    def test_encerrar_sem_desfecho_400(self):
        self.client.force_authenticate(self.esp)
        resp = self.client.post(
            self._url(), {"estado": "ENCERRADO", "parecer": "Laudo."}
        )
        self.assertEqual(resp.status_code, 400)
        self.assertIn("desfecho", resp.data)

    def test_encerrar_com_parecer_e_devolutiva_ok(self):
        self.client.force_authenticate(self.esp)
        resp = self.client.post(
            self._url(),
            {
                "estado": "ENCERRADO",
                "parecer": "Conduta definida; alta do matriciamento.",
                "desfecho": "RESOLVIDO_APS",
                "conduta": "Manter sertralina 50mg; reavaliar em 30 dias.",
                "plano_acompanhamento": "Consulta APS mensal.",
                "sinais_alerta": "Ideação suicida -> reencaminhar.",
            },
        )
        self.assertEqual(resp.status_code, 200)
        self.caso.refresh_from_db()
        self.assertEqual(self.caso.estado, Caso.Estado.ENCERRADO)
        self.assertIn("Conduta definida", self.caso.parecer_final)
        self.assertEqual(self.caso.desfecho, Caso.Desfecho.RESOLVIDO_APS)
        self.assertIn("sertralina", self.caso.conduta)
        self.assertIn("mensal", self.caso.plano_acompanhamento)
        self.assertIn("reencaminhar", self.caso.sinais_alerta)

    def test_aps_nao_pode_encerrar_403(self):
        self.client.force_authenticate(self.aps)
        resp = self.client.post(self._url(), {"estado": "ENCERRADO", "parecer": "x"})
        self.assertEqual(resp.status_code, 403)


class CasoFeedbackTests(APITestCase):
    """Feedback pos-encerramento (S8-02)."""

    @classmethod
    def setUpTestData(cls):
        cls.ubs = Unidade.objects.create(nome="UBS A", tipo=Unidade.Tipo.APS)
        cls.caps = Unidade.objects.create(nome="CAPS II", tipo=Unidade.Tipo.CAPS)
        cls.aps = User.objects.create_user(
            username="aps",
            email="aps@t.com",
            password="x",
            perfil=User.Perfil.APS,
            unidade=cls.ubs,
        )
        cls.esp = User.objects.create_user(
            username="esp",
            email="esp@t.com",
            password="x",
            perfil=User.Perfil.ESPECIALIZADO,
            unidade=cls.caps,
        )

    def _caso(self, encerrado=False):
        caso = Caso.objects.create(
            prontuario="P1",
            descricao="d",
            unidade_origem=self.ubs,
            unidade_destino=self.caps,
            criador=self.aps,
        )
        if encerrado:
            caso._autor = self.esp
            caso.estado = Caso.Estado.EM_DISCUSSAO
            caso.save()
            caso._autor = self.esp
            caso.parecer_final = "parecer"
            caso.estado = Caso.Estado.ENCERRADO
            caso.save()
        return caso

    def _url(self, caso):
        return f"/api/casos/{caso.id}/feedback/"

    def test_aps_avalia_apos_encerramento(self):
        caso = self._caso(encerrado=True)
        self.client.force_authenticate(self.aps)
        resp = self.client.post(
            self._url(caso), {"nota": 5, "comentario": "Otimo apoio."}
        )
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(resp.data["nota"], 5)

    def test_nao_avalia_antes_de_encerrar_400(self):
        caso = self._caso()
        self.client.force_authenticate(self.aps)
        resp = self.client.post(self._url(caso), {"nota": 4})
        self.assertEqual(resp.status_code, 400)

    def test_apenas_criador_avalia_403(self):
        caso = self._caso(encerrado=True)
        self.client.force_authenticate(self.esp)
        resp = self.client.post(self._url(caso), {"nota": 4})
        self.assertEqual(resp.status_code, 403)

    def test_avaliacao_unica_por_caso_400(self):
        caso = self._caso(encerrado=True)
        self.client.force_authenticate(self.aps)
        self.client.post(self._url(caso), {"nota": 5})
        resp = self.client.post(self._url(caso), {"nota": 3})
        self.assertEqual(resp.status_code, 400)

    def test_nota_fora_do_intervalo_400(self):
        caso = self._caso(encerrado=True)
        self.client.force_authenticate(self.aps)
        resp = self.client.post(self._url(caso), {"nota": 6})
        self.assertEqual(resp.status_code, 400)

    def test_encerramento_gera_notificacao_de_feedback(self):
        from notificacoes.models import Notificacao

        self._caso(encerrado=True)
        self.assertTrue(
            Notificacao.objects.filter(
                destinatario=self.aps, tipo=Notificacao.Tipo.FEEDBACK
            ).exists()
        )


class CasoPDFTests(APITestCase):
    """Exportacao do caso em PDF (S8-03 / S8-07)."""

    @classmethod
    def setUpTestData(cls):
        cls.ubs = Unidade.objects.create(nome="UBS A", tipo=Unidade.Tipo.APS)
        cls.caps = Unidade.objects.create(nome="CAPS II", tipo=Unidade.Tipo.CAPS)
        cls.outra = Unidade.objects.create(nome="Amb Z", tipo=Unidade.Tipo.AMBULATORIO)
        cls.aps = User.objects.create_user(
            username="aps",
            email="aps@t.com",
            password="x",
            first_name="Ana",
            last_name="P",
            perfil=User.Perfil.APS,
            unidade=cls.ubs,
        )
        cls.esp = User.objects.create_user(
            username="esp",
            email="esp@t.com",
            password="x",
            first_name="Rafa",
            last_name="M",
            perfil=User.Perfil.ESPECIALIZADO,
            unidade=cls.caps,
        )
        cls.esp_outra = User.objects.create_user(
            username="espo",
            email="espo@t.com",
            password="x",
            perfil=User.Perfil.ESPECIALIZADO,
            unidade=cls.outra,
        )

    def setUp(self):
        self.caso = Caso.objects.create(
            prontuario="PRT-PDF",
            descricao="Descricao do caso.",
            unidade_origem=self.ubs,
            unidade_destino=self.caps,
            criador=self.aps,
        )
        self.caso._autor = self.esp
        self.caso.estado = Caso.Estado.EM_DISCUSSAO
        self.caso.save()
        from casos.models import Comentario

        Comentario.objects.create(
            caso=self.caso, autor=self.esp, texto="Sugiro conduta."
        )
        self.caso._autor = self.esp
        self.caso.parecer_final = "Parecer conclusivo do especialista."
        self.caso.estado = Caso.Estado.ENCERRADO
        self.caso.save()

    def _url(self):
        return f"/api/casos/{self.caso.id}/pdf/"

    def test_conteudo_do_relatorio(self):
        from casos.pdf import montar_secoes

        s = montar_secoes(self.caso)
        self.assertEqual(s["parecer"], "Parecer conclusivo do especialista.")
        self.assertEqual(s["descricao"], "Descricao do caso.")
        self.assertTrue(any("PRT-PDF" == v for _, v in s["dados"]))
        self.assertTrue(any("Sugiro conduta." == c[1] for c in s["comentarios"]))
        # historico com abertura + transicoes
        self.assertGreaterEqual(len(s["historico"]), 3)

    def test_relatorio_inclui_devolutiva(self):
        from casos.pdf import montar_secoes

        self.caso.desfecho = Caso.Desfecho.RESOLVIDO_APS
        self.caso.conduta = "Ajustar medicação"
        self.caso.plano_acompanhamento = "Retorno em 30 dias"
        self.caso.sinais_alerta = "Piora do humor"
        self.caso.save(
            update_fields=[
                "desfecho",
                "conduta",
                "plano_acompanhamento",
                "sinais_alerta",
            ]
        )
        s = montar_secoes(self.caso)
        self.assertEqual(s["desfecho"], "Resolvido na APS")
        self.assertEqual(s["devolutiva"]["conduta"], "Ajustar medicação")
        self.assertEqual(s["devolutiva"]["plano_acompanhamento"], "Retorno em 30 dias")
        self.assertEqual(s["devolutiva"]["sinais_alerta"], "Piora do humor")

    def test_endpoint_retorna_pdf(self):
        self.client.force_authenticate(self.aps)
        resp = self.client.get(self._url())
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp["Content-Type"], "application/pdf")
        self.assertTrue(resp.content.startswith(b"%PDF"))
        self.assertIn("PRT-PDF", resp["Content-Disposition"])

    def test_fora_de_escopo_404(self):
        self.client.force_authenticate(self.esp_outra)
        resp = self.client.get(self._url())
        self.assertEqual(resp.status_code, 404)

    def test_anonimo_401(self):
        resp = self.client.get(self._url())
        self.assertEqual(resp.status_code, 401)


class CpfValidatorTests(TestCase):
    """Validação/normalização de CPF (identificador do caso)."""

    def test_cpf_valido_e_invalido(self):
        from .validators import cpf_valido, validar_cpf

        self.assertTrue(cpf_valido("111.444.777-35"))
        self.assertTrue(cpf_valido("11144477735"))
        self.assertFalse(cpf_valido("111.444.777-00"))  # DV errado
        self.assertFalse(cpf_valido("11111111111"))  # todos iguais
        self.assertFalse(cpf_valido("123"))  # curto
        self.assertEqual(validar_cpf("111.444.777-35"), "11144477735")


class CasoCpfApiTests(APITestCase):
    """CPF via API: normaliza máscara e rejeita inválido."""

    @classmethod
    def setUpTestData(cls):
        cls.ubs = Unidade.objects.create(nome="UBS", tipo=Unidade.Tipo.APS)
        cls.caps = Unidade.objects.create(nome="CAPS", tipo=Unidade.Tipo.CAPS)
        cls.aps = User.objects.create_user(
            username="apsc",
            email="apsc@t.com",
            password="x",
            perfil=User.Perfil.APS,
            unidade=cls.ubs,
        )

    def test_cria_com_cpf_mascarado_normaliza(self):
        self.client.force_authenticate(self.aps)
        resp = self.client.post(
            "/api/casos/",
            {
                "prontuario": "111.444.777-35",
                "descricao": "x" * 10,
                "unidade_destino": self.caps.id,
            },
        )
        self.assertEqual(resp.status_code, 201, resp.data)
        self.assertEqual(resp.data["prontuario"], "11144477735")

    def test_rejeita_cpf_invalido(self):
        self.client.force_authenticate(self.aps)
        resp = self.client.post(
            "/api/casos/",
            {
                "prontuario": "111.444.777-00",
                "descricao": "x" * 10,
                "unidade_destino": self.caps.id,
            },
        )
        self.assertEqual(resp.status_code, 400)
        self.assertIn("prontuario", resp.data)
