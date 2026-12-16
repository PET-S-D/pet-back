from django.contrib.auth import get_user_model
from django.core.cache import cache
from rest_framework.test import APITestCase

from accounts.models import Unidade
from casos.models import Caso

User = get_user_model()


class RelatoriosTests(APITestCase):
    """Agregadores de relatorios (S9-01/02/07)."""

    def setUp(self):
        # O resumo é cacheado (LocMem). Limpa entre testes para que mutações de
        # um teste não vazem para outro pelo cache compartilhado.
        cache.clear()

    @classmethod
    def setUpTestData(cls):
        cls.ubs = Unidade.objects.create(nome="UBS A", tipo=Unidade.Tipo.APS)
        cls.caps = Unidade.objects.create(nome="CAPS II", tipo=Unidade.Tipo.CAPS)
        cls.ambul = Unidade.objects.create(
            nome="Ambulatorio X", tipo=Unidade.Tipo.AMBULATORIO
        )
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
            first_name="Rafa",
            last_name="M",
            perfil=User.Perfil.ESPECIALIZADO,
            unidade=cls.caps,
        )
        cls.gestor = User.objects.create_user(
            username="gestor",
            email="g@t.com",
            password="x",
            perfil=User.Perfil.GESTOR,
        )

        # 3 casos p/ CAPS: 1 aberto, 1 em discussao (esp atuou), 1 encerrado
        cls.c1 = cls._caso("P1", cls.caps)
        cls.c2 = cls._caso("P2", cls.caps, estado=Caso.Estado.EM_DISCUSSAO)
        cls.c3 = cls._caso("P3", cls.caps, estado=Caso.Estado.ENCERRADO)
        # 1 caso p/ ambulatorio, aberto
        cls.c4 = cls._caso("P4", cls.ambul)

    @classmethod
    def _caso(cls, pront, destino, estado=None):
        caso = Caso.objects.create(
            prontuario=pront,
            descricao="d",
            unidade_origem=cls.ubs,
            unidade_destino=destino,
            criador=cls.aps,
        )
        if estado:
            caso._autor = cls.esp
            caso.estado = estado
            caso.save()
        return caso

    # ── Permissão ──────────────────────────────────────────────────────
    def test_aps_nao_acessa_403(self):
        self.client.force_authenticate(self.aps)
        self.assertEqual(self.client.get("/api/relatorios/resumo/").status_code, 403)

    def test_esp_nao_acessa_403(self):
        self.client.force_authenticate(self.esp)
        self.assertEqual(self.client.get("/api/relatorios/resumo/").status_code, 403)

    def test_anonimo_401(self):
        self.assertEqual(self.client.get("/api/relatorios/resumo/").status_code, 401)

    # ── Resumo (S9-01) ─────────────────────────────────────────────────
    def test_resumo_totais(self):
        self.client.force_authenticate(self.gestor)
        data = self.client.get("/api/relatorios/resumo/").data
        self.assertEqual(data["total"], 4)
        self.assertEqual(data["encerrados"], 1)
        self.assertEqual(data["abertos"], 3)  # aberto + em_discussao + aberto

    def test_resumo_por_estado_e_unidade(self):
        self.client.force_authenticate(self.gestor)
        data = self.client.get("/api/relatorios/resumo/").data
        por_estado = {r["estado"]: r["total"] for r in data["por_estado"]}
        self.assertEqual(por_estado.get("ABERTO"), 2)
        self.assertEqual(por_estado.get("ENCERRADO"), 1)
        por_unidade = {r["unidade"]: r["total"] for r in data["por_unidade_destino"]}
        self.assertEqual(por_unidade["CAPS II"], 3)
        self.assertEqual(por_unidade["Ambulatorio X"], 1)

    def test_resumo_filtro_por_unidade(self):
        self.client.force_authenticate(self.gestor)
        data = self.client.get(
            "/api/relatorios/resumo/", {"unidade": self.caps.id}
        ).data
        self.assertEqual(data["total"], 3)

    def test_tempo_medio_encerramento_presente(self):
        self.client.force_authenticate(self.gestor)
        data = self.client.get("/api/relatorios/resumo/").data
        # ha 1 encerrado -> tempo medio nao nulo
        self.assertIsNotNone(data["tempo_medio_encerramento_horas"])

    def test_resolutividade(self):
        # Marca o caso encerrado como resolvido na APS.
        Caso.objects.filter(estado=Caso.Estado.ENCERRADO).update(
            desfecho=Caso.Desfecho.RESOLVIDO_APS
        )
        self.client.force_authenticate(self.gestor)
        r = self.client.get("/api/relatorios/resumo/").data["resolutividade"]
        self.assertEqual(r["resolvido_aps"], 1)
        self.assertEqual(r["encaminhado"], 0)
        self.assertEqual(r["taxa_aps"], 100.0)

    def test_resolutividade_sem_encerrados_taxa_nula(self):
        Caso.objects.filter(estado=Caso.Estado.ENCERRADO).update(
            estado=Caso.Estado.ABERTO
        )
        self.client.force_authenticate(self.gestor)
        r = self.client.get("/api/relatorios/resumo/").data["resolutividade"]
        self.assertIsNone(r["taxa_aps"])

    # ── Produtividade (S9-02) ──────────────────────────────────────────
    def test_produtividade_conta_casos_atendidos(self):
        self.client.force_authenticate(self.gestor)
        data = self.client.get("/api/relatorios/produtividade/").data
        linha = next(
            p for p in data["profissionais"] if p["especialista_id"] == self.esp.id
        )
        # esp atuou em c2 (em_discussao) e c3 (encerrado)
        self.assertEqual(linha["casos_atendidos"], 2)
        self.assertEqual(linha["unidade"], "CAPS II")


class ExportTests(APITestCase):
    """Exportacao CSV/XLSX (S9-03)."""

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
        cls.gestor = User.objects.create_user(
            username="gestor",
            email="g@t.com",
            password="x",
            perfil=User.Perfil.GESTOR,
        )
        Caso.objects.create(
            prontuario="P1",
            descricao="d",
            unidade_origem=cls.ubs,
            unidade_destino=cls.caps,
            criador=cls.aps,
        )

    URL = "/api/relatorios/casos/export/"

    def test_csv_gestor(self):
        self.client.force_authenticate(self.gestor)
        resp = self.client.get(self.URL)
        self.assertEqual(resp.status_code, 200)
        self.assertIn("text/csv", resp["Content-Type"])
        bruto = b"".join(resp.streaming_content)
        self.assertTrue(bruto.startswith(b"\xef\xbb\xbf"))  # BOM p/ Excel
        conteudo = bruto.decode("utf-8-sig")
        self.assertIn("Prontuário", conteudo)
        self.assertIn("P1", conteudo)

    def test_xlsx_gestor(self):
        self.client.force_authenticate(self.gestor)
        resp = self.client.get(self.URL, {"formato": "xlsx"})
        self.assertEqual(resp.status_code, 200)
        self.assertIn("spreadsheetml", resp["Content-Type"])
        self.assertTrue(len(resp.content) > 0)

    def test_export_aps_403(self):
        self.client.force_authenticate(self.aps)
        self.assertEqual(self.client.get(self.URL).status_code, 403)


class SerieTemporalTests(APITestCase):
    """Serie temporal de casos por mes (S9-05)."""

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
        cls.gestor = User.objects.create_user(
            username="gestor",
            email="g@t.com",
            password="x",
            perfil=User.Perfil.GESTOR,
        )
        for p in ("A", "B", "C"):
            Caso.objects.create(
                prontuario=p,
                descricao="d",
                unidade_origem=cls.ubs,
                unidade_destino=cls.caps,
                criador=cls.aps,
            )

    def test_temporal_gestor(self):
        self.client.force_authenticate(self.gestor)
        data = self.client.get("/api/relatorios/temporal/").data
        self.assertIn("meses", data)
        total = sum(m["total"] for m in data["meses"])
        self.assertEqual(total, 3)

    def test_temporal_aps_403(self):
        self.client.force_authenticate(self.aps)
        self.assertEqual(self.client.get("/api/relatorios/temporal/").status_code, 403)


class GeograficoTests(APITestCase):
    """Distribuição geográfica da demanda (GEO-B5/B6)."""

    URL = "/api/relatorios/geografico/"

    @classmethod
    def setUpTestData(cls):
        cls.ubs = Unidade.objects.create(nome="UBS A", tipo=Unidade.Tipo.APS)
        cls.caps = Unidade.objects.create(
            nome="CAPS Maceio",
            tipo=Unidade.Tipo.CAPS,
            municipio="Maceio",
            latitude="-9.65",
            longitude="-35.73",
        )
        cls.amb = Unidade.objects.create(
            nome="Amb Arapiraca",
            tipo=Unidade.Tipo.AMBULATORIO,
            municipio="Arapiraca",
        )
        cls.aps = User.objects.create_user(
            username="aps",
            email="aps@t.com",
            password="x",
            perfil=User.Perfil.APS,
            unidade=cls.ubs,
        )
        cls.gestor = User.objects.create_user(
            username="gestor",
            email="g@t.com",
            password="x",
            perfil=User.Perfil.GESTOR,
        )
        # 2 casos p/ CAPS Maceio, 1 p/ Amb Arapiraca
        for pront, destino in (("P1", cls.caps), ("P2", cls.caps), ("P3", cls.amb)):
            Caso.objects.create(
                prontuario=pront,
                descricao="d",
                unidade_origem=cls.ubs,
                unidade_destino=destino,
                criador=cls.aps,
            )

    def test_por_municipio(self):
        self.client.force_authenticate(self.gestor)
        data = self.client.get(self.URL).data
        por_mun = {r["municipio"]: r["total"] for r in data["por_municipio"]}
        self.assertEqual(por_mun["Maceio"], 2)
        self.assertEqual(por_mun["Arapiraca"], 1)

    def test_por_unidade_so_com_coordenadas(self):
        self.client.force_authenticate(self.gestor)
        data = self.client.get(self.URL).data
        # apenas CAPS Maceio tem lat/lng
        self.assertEqual(len(data["por_unidade"]), 1)
        u = data["por_unidade"][0]
        self.assertEqual(u["nome"], "CAPS Maceio")
        self.assertEqual(u["total"], 2)
        self.assertAlmostEqual(u["latitude"], -9.65, places=2)

    def test_filtro_por_municipio(self):
        self.client.force_authenticate(self.gestor)
        data = self.client.get(self.URL, {"municipio": "arap"}).data
        por_mun = {r["municipio"]: r["total"] for r in data["por_municipio"]}
        self.assertEqual(por_mun, {"Arapiraca": 1})

    def test_aps_403(self):
        self.client.force_authenticate(self.aps)
        self.assertEqual(self.client.get(self.URL).status_code, 403)


class CargaUnidadesTests(APITestCase):
    """Heatmap de carga por unidade de destino (casos ativos)."""

    @classmethod
    def setUpTestData(cls):
        cls.ubs = Unidade.objects.create(nome="UBS A", tipo=Unidade.Tipo.APS)
        cls.caps = Unidade.objects.create(nome="CAPS II", tipo=Unidade.Tipo.CAPS)
        cls.ambul = Unidade.objects.create(
            nome="Ambulatorio X", tipo=Unidade.Tipo.AMBULATORIO
        )
        cls.aps = User.objects.create_user(
            username="aps2",
            email="aps2@t.com",
            password="x",
            perfil=User.Perfil.APS,
            unidade=cls.ubs,
        )
        cls.gestor = User.objects.create_user(
            username="gestor2",
            email="g2@t.com",
            password="x",
            perfil=User.Perfil.GESTOR,
        )

        def caso(pront, destino, estado=None):
            c = Caso.objects.create(
                prontuario=pront,
                descricao="d",
                unidade_origem=cls.ubs,
                unidade_destino=destino,
                criador=cls.aps,
            )
            if estado:
                c._autor = cls.aps
                c.estado = estado
                c.save()
            return c

        caso("H1", cls.caps)  # ABERTO
        caso("H2", cls.caps, estado=Caso.Estado.EM_DISCUSSAO)
        caso("H3", cls.caps, estado=Caso.Estado.ENCERRADO)  # não conta (fechado)
        caso("H4", cls.ambul)  # ABERTO

    URL = "/api/relatorios/carga-unidades/"

    def test_aps_nao_acessa_403(self):
        self.client.force_authenticate(self.aps)
        self.assertEqual(self.client.get(self.URL).status_code, 403)

    def test_carga_matriz(self):
        self.client.force_authenticate(self.gestor)
        data = self.client.get(self.URL).data
        self.assertEqual(len(data["estados"]), 4)
        self.assertEqual(data["max_total"], 2)
        # ordenado por carga desc: CAPS (2) antes do Ambulatorio (1)
        self.assertEqual(data["unidades"][0]["nome"], "CAPS II")
        self.assertEqual(data["unidades"][0]["total"], 2)
        self.assertEqual(data["unidades"][0]["por_estado"]["ABERTO"], 1)
        self.assertEqual(data["unidades"][0]["por_estado"]["EM_DISCUSSAO"], 1)
        self.assertEqual(data["unidades"][1]["nome"], "Ambulatorio X")
        self.assertEqual(data["unidades"][1]["total"], 1)


class RelatorioGestorUnidadeTests(APITestCase):
    """Gestor de unidade vê relatórios só da própria unidade."""

    @classmethod
    def setUpTestData(cls):
        cls.ubs = Unidade.objects.create(nome="UBS", tipo=Unidade.Tipo.APS)
        cls.caps = Unidade.objects.create(nome="CAPS A", tipo=Unidade.Tipo.CAPS)
        cls.ambul = Unidade.objects.create(nome="Ambul", tipo=Unidade.Tipo.AMBULATORIO)
        cls.aps = User.objects.create_user(
            username="apsr",
            email="apsr@t.com",
            password="x",
            perfil=User.Perfil.APS,
            unidade=cls.ubs,
        )
        cls.gestor_u = User.objects.create_user(
            username="gur",
            email="gur@t.com",
            password="x",
            perfil=User.Perfil.GESTOR,
            unidade=cls.caps,
        )
        for i in range(3):
            Caso.objects.create(
                prontuario=f"A{i}",
                descricao="d",
                unidade_origem=cls.ubs,
                unidade_destino=cls.caps,
                criador=cls.aps,
            )
        Caso.objects.create(
            prontuario="B0",
            descricao="d",
            unidade_origem=cls.ubs,
            unidade_destino=cls.ambul,
            criador=cls.aps,
        )

    def test_resumo_escopado_a_unidade(self):
        self.client.force_authenticate(self.gestor_u)
        data = self.client.get("/api/relatorios/resumo/").data
        self.assertEqual(data["total"], 3)  # só os do CAPS A, não o do Ambul

    def test_nao_escapa_passando_outra_unidade(self):
        # tenta forçar outra unidade via query -> ignorado (continua a própria)
        self.client.force_authenticate(self.gestor_u)
        data = self.client.get(
            "/api/relatorios/resumo/", {"unidade": self.ambul.id}
        ).data
        self.assertEqual(data["total"], 3)


class RelatorioPDFTests(APITestCase):
    """Relatório executivo em PDF (S9-06)."""

    def setUp(self):
        cache.clear()

    @classmethod
    def setUpTestData(cls):
        cls.ubs = Unidade.objects.create(nome="UBS P", tipo=Unidade.Tipo.APS)
        cls.caps = Unidade.objects.create(nome="CAPS P", tipo=Unidade.Tipo.CAPS)
        cls.aps = User.objects.create_user(
            username="apsp",
            email="apsp@t.com",
            password="x",
            perfil=User.Perfil.APS,
            unidade=cls.ubs,
        )
        cls.esp = User.objects.create_user(
            username="espp",
            email="espp@t.com",
            password="x",
            first_name="Rafa",
            last_name="M",
            perfil=User.Perfil.ESPECIALIZADO,
            unidade=cls.caps,
        )
        cls.gestor = User.objects.create_user(
            username="gp",
            email="gp@t.com",
            password="x",
            perfil=User.Perfil.GESTOR,
        )
        # 1 aberto, 1 encerrado resolvido na APS, 1 encerrado encaminhado
        cls._caso("Q1", Caso.Estado.ABERTO)
        cls._caso("Q2", Caso.Estado.ENCERRADO, Caso.Desfecho.RESOLVIDO_APS)
        cls._caso("Q3", Caso.Estado.ENCERRADO, Caso.Desfecho.ENCAMINHADO)

    @classmethod
    def _caso(cls, pront, estado, desfecho=""):
        caso = Caso.objects.create(
            prontuario=pront,
            descricao="d",
            unidade_origem=cls.ubs,
            unidade_destino=cls.caps,
            criador=cls.aps,
        )
        if estado != Caso.Estado.ABERTO:
            caso._autor = cls.esp
            caso.estado = estado
            caso.desfecho = desfecho
            caso.parecer_final = "parecer"
            caso.save()
        return caso

    def test_pdf_gestor_recebe_pdf(self):
        self.client.force_authenticate(self.gestor)
        resp = self.client.get("/api/relatorios/export-pdf/")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp["Content-Type"], "application/pdf")
        self.assertIn("attachment", resp["Content-Disposition"])
        conteudo = b"".join(resp.streaming_content) if resp.streaming else resp.content
        self.assertTrue(conteudo.startswith(b"%PDF"))
        self.assertGreater(len(conteudo), 1000)

    def test_pdf_aps_403(self):
        self.client.force_authenticate(self.aps)
        self.assertEqual(
            self.client.get("/api/relatorios/export-pdf/").status_code, 403
        )

    def test_pdf_anonimo_401(self):
        self.assertEqual(
            self.client.get("/api/relatorios/export-pdf/").status_code, 401
        )

    def test_secoes_executivo_calcula_resolutividade(self):
        from relatorios.pdf import montar_secoes_executivo

        secoes = montar_secoes_executivo({})
        # taxa_aps = 1 resolvido / (1 resolvido + 1 encaminhado) = 50%
        resol = dict(secoes["resolutividade"])
        self.assertEqual(resol["Taxa de resolução na APS"], "50.0%")
        self.assertEqual(resol["Resolvidos na APS"], "1")
        self.assertEqual(resol["Encaminhados para a especializada"], "1")
        # visão geral reflete 3 casos (1 aberto, 2 encerrados)
        vg = dict(secoes["visao_geral"])
        self.assertEqual(vg["Total de casos"], "3")
        self.assertEqual(vg["Encerrados"], "2")
