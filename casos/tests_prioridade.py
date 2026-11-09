"""Bloco de priorização: escore/SLA e painel 'pendentes hoje'."""

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework.test import APITestCase

from accounts.models import Unidade
from casos.models import Caso
from casos import prioridade

User = get_user_model()


class PrioridadeTests(APITestCase):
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

    def _caso(self, pront="P1", estado=Caso.Estado.ABERTO, idade_dias=0):
        caso = Caso.objects.create(
            prontuario=pront,
            descricao="d",
            unidade_origem=self.ubs,
            unidade_destino=self.caps,
            criador=self.aps,
        )
        Caso.objects.filter(pk=caso.pk).update(
            estado=estado, updated_at=timezone.now() - timedelta(days=idade_dias)
        )
        return Caso.objects.get(pk=caso.pk)

    # ── Lógica ──────────────────────────────────────────────────────────
    def test_sla_vencido_e_prioridade_alta(self):
        caso = self._caso(estado=Caso.Estado.ABERTO, idade_dias=10)  # SLA=3
        self.assertEqual(prioridade.sla_status(caso), "vencido")
        r = prioridade.resumo(caso)
        self.assertEqual(r["prioridade"], "alta")
        self.assertGreaterEqual(r["escore"], 70)

    def test_sla_ok_prioridade_baixa(self):
        caso = self._caso(estado=Caso.Estado.EM_DISCUSSAO, idade_dias=1)  # SLA=7
        self.assertEqual(prioridade.sla_status(caso), "ok")
        self.assertEqual(prioridade.resumo(caso)["prioridade"], "baixa")

    def test_estado_final_sem_sla(self):
        caso = self._caso(estado=Caso.Estado.ENCERRADO, idade_dias=100)
        self.assertEqual(prioridade.sla_status(caso), "ok")
        self.assertEqual(prioridade.escore(caso), 0)

    # ── Serializer expõe os campos ──────────────────────────────────────
    def test_listagem_inclui_prioridade(self):
        self._caso(estado=Caso.Estado.ABERTO, idade_dias=10)
        self.client.force_authenticate(self.aps)
        data = self.client.get("/api/casos/").data
        item = data["results"][0]
        self.assertIn("prioridade", item)
        self.assertIn("sla", item)
        self.assertIn("escore", item)

    # ── Painel "pendentes hoje" ─────────────────────────────────────────
    def test_painel_especializado_mostra_abertos(self):
        self._caso(pront="A", estado=Caso.Estado.ABERTO, idade_dias=5)
        self._caso(pront="B", estado=Caso.Estado.ENCERRADO, idade_dias=5)
        self.client.force_authenticate(self.esp)
        data = self.client.get("/api/casos/painel/").data
        prontuarios = [c["prontuario"] for c in data]
        self.assertIn("A", prontuarios)
        self.assertNotIn("B", prontuarios)

    def test_painel_aps_mostra_aguardando_complemento(self):
        self._caso(pront="C", estado=Caso.Estado.AGUARDANDO_COMPLEMENTO, idade_dias=2)
        self._caso(pront="D", estado=Caso.Estado.ABERTO, idade_dias=2)
        self.client.force_authenticate(self.aps)
        data = self.client.get("/api/casos/painel/").data
        prontuarios = [c["prontuario"] for c in data]
        self.assertEqual(prontuarios, ["C"])  # APS só age em complemento

    def test_painel_ordena_por_escore(self):
        self._caso(pront="velho", estado=Caso.Estado.ABERTO, idade_dias=20)
        self._caso(pront="novo", estado=Caso.Estado.ABERTO, idade_dias=1)
        self.client.force_authenticate(self.esp)
        data = self.client.get("/api/casos/painel/").data
        self.assertEqual(data[0]["prontuario"], "velho")
