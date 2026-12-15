"""LGPD: anonimização de casos antigos (S11-02)."""

from datetime import timedelta
from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.utils import timezone
from rest_framework.test import APITestCase

from accounts.models import Unidade
from casos.models import Caso, CasoHistorico

User = get_user_model()


class AnonimizacaoTests(APITestCase):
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

    def _caso(self, pront, estado=Caso.Estado.ENCERRADO, idade_dias=0):
        caso = Caso.objects.create(
            prontuario=pront,
            descricao="dado sensível",
            parecer_final="parecer sensível",
            unidade_origem=self.ubs,
            unidade_destino=self.caps,
            criador=self.aps,
        )
        quando = timezone.now() - timedelta(days=idade_dias)
        Caso.objects.filter(pk=caso.pk).update(estado=estado, updated_at=quando)
        # Para casos encerrados, registra a transição ENCERRADO na trilha com a
        # data desejada (a retenção se baseia nela, não em updated_at).
        if estado == Caso.Estado.ENCERRADO:
            h = CasoHistorico.objects.create(
                caso=caso, estado_novo=Caso.Estado.ENCERRADO, autor=self.aps
            )
            CasoHistorico.objects.filter(pk=h.pk).update(created_at=quando)
        return Caso.objects.get(pk=caso.pk)

    # ── Método do modelo ────────────────────────────────────────────────
    def test_anonimizar_remove_dados_sensiveis(self):
        caso = self._caso("P1")
        caso.anonimizar()
        caso.refresh_from_db()
        self.assertTrue(caso.anonimizado)
        self.assertEqual(caso.prontuario, f"ANON-{caso.pk}")
        self.assertNotIn("sensível", caso.descricao)
        self.assertEqual(caso.parecer_final, "")
        # metadados preservados
        self.assertEqual(caso.unidade_destino, self.caps)

    def test_anonimizar_remove_devolutiva(self):
        caso = self._caso("P9")
        caso.desfecho = Caso.Desfecho.RESOLVIDO_APS
        caso.conduta = "ajuste de medicação sensível"
        caso.plano_acompanhamento = "retorno em 30 dias sensível"
        caso.sinais_alerta = "ideação sensível"
        caso.save(
            update_fields=[
                "desfecho",
                "conduta",
                "plano_acompanhamento",
                "sinais_alerta",
            ]
        )
        caso.anonimizar()
        caso.refresh_from_db()
        # Texto clínico livre é removido...
        self.assertEqual(caso.conduta, "")
        self.assertEqual(caso.plano_acompanhamento, "")
        self.assertEqual(caso.sinais_alerta, "")
        # ...mas o desfecho (categoria agregada, não identificável) é preservado
        # para os indicadores de resolutividade históricos.
        self.assertEqual(caso.desfecho, Caso.Desfecho.RESOLVIDO_APS)

    def test_anonimizar_e_idempotente(self):
        caso = self._caso("P1")
        caso.anonimizar()
        marca = caso.anonimizado_em
        caso.anonimizar()
        caso.refresh_from_db()
        self.assertEqual(caso.anonimizado_em, marca)

    # ── Comando de retenção ─────────────────────────────────────────────
    def test_comando_anonimiza_apenas_encerrados_antigos(self):
        antigo = self._caso("ANTIGO", idade_dias=2000)
        recente = self._caso("RECENTE", idade_dias=10)
        aberto = self._caso("ABERTO", estado=Caso.Estado.ABERTO, idade_dias=2000)

        call_command("anonimizar_casos", "--dias", "1825", stdout=StringIO())

        antigo.refresh_from_db()
        recente.refresh_from_db()
        aberto.refresh_from_db()
        self.assertTrue(antigo.anonimizado)
        self.assertFalse(recente.anonimizado)  # dentro do prazo
        self.assertFalse(aberto.anonimizado)  # não encerrado

    def test_comando_dry_run_nao_altera(self):
        antigo = self._caso("ANTIGO", idade_dias=2000)
        out = StringIO()
        call_command("anonimizar_casos", "--dry-run", stdout=out)
        antigo.refresh_from_db()
        self.assertFalse(antigo.anonimizado)
        self.assertIn("dry-run", out.getvalue())
