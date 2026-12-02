from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from accounts.models import Unidade
from agendamento.models import Reuniao

from .models import Anexo, Caso, CasoHistorico, Comentario
from .resumo import resumo_caso

User = get_user_model()


class ResumoCasoTests(TestCase):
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

    def _caso(self, **kw):
        defaults = dict(
            prontuario="11144477735",
            descricao="Caso para resumo.",
            unidade_origem=self.origem,
            unidade_destino=self.destino,
            criador=self.aps,
        )
        defaults.update(kw)
        return Caso.objects.create(**defaults)

    def test_caso_aberto_tem_texto_e_destaques(self):
        caso = self._caso()
        r = resumo_caso(caso)
        self.assertIn("111.444.777-35", r["texto"])
        self.assertIn("Em andamento", r["texto"])
        labels = [d["label"] for d in r["destaques"]]
        self.assertEqual(
            labels, ["Estado", "Aberto há", "Reuniões", "Anexos", "Comentários"]
        )

    def test_contagens_refletem_relacionados(self):
        caso = self._caso()
        Comentario.objects.create(caso=caso, autor=self.aps, texto="oi")
        Anexo.objects.create(
            caso=caso,
            arquivo="anexos/x.pdf",
            nome="x.pdf",
            tamanho=1,
            enviado_por=self.aps,
        )
        reun = Reuniao.objects.create(
            caso=caso, data_hora=timezone.now() + timedelta(days=2), criado_por=self.aps
        )
        reun.participantes.add(self.aps)
        r = resumo_caso(caso)
        destaques = {d["label"]: d["valor"] for d in r["destaques"]}
        self.assertEqual(destaques["Comentários"], "1")
        self.assertEqual(destaques["Anexos"], "1")
        self.assertEqual(destaques["Reuniões"], "1")
        self.assertIn("Próxima reunião", r["texto"])
        self.assertIsNotNone(r["proxima_reuniao"])

    def test_encerrado_inclui_parecer(self):
        caso = self._caso(
            estado=Caso.Estado.ENCERRADO, parecer_final="Conduta definida."
        )
        CasoHistorico.objects.create(
            caso=caso,
            estado_anterior=Caso.Estado.EM_DISCUSSAO,
            estado_novo=Caso.Estado.ENCERRADO,
            autor=self.aps,
        )
        r = resumo_caso(caso)
        self.assertIn("Encerrado", r["texto"])
        self.assertIn("Conduta definida.", r["texto"])
