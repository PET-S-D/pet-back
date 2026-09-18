from rest_framework import viewsets
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated

from casos.models import Caso
from casos.transitions import papel_no_caso

from . import google_sync
from .models import Reuniao
from .serializers import ReuniaoSerializer, participantes_do_caso


class ReuniaoViewSet(viewsets.ModelViewSet):
    """
    CRUD de reuniões (S6-01).

    Cada usuário vê e gerencia as reuniões das quais participa. Criar uma
    reunião exige ser participante do caso (criador APS ou especialista do
    destino). Filtros opcionais: `?caso=<id>`, `?de=YYYY-MM-DD`,
    `?ate=YYYY-MM-DD` (para a agenda pessoal — S6-05).
    """

    serializer_class = ReuniaoSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        qs = (
            Reuniao.objects.filter(participantes=self.request.user)
            .select_related("caso", "criado_por")
            .prefetch_related("participantes")
            .distinct()
        )
        params = self.request.query_params
        caso = params.get("caso")
        if caso:
            qs = qs.filter(caso=caso)
        de = params.get("de")
        if de:
            qs = qs.filter(data_hora__date__gte=de)
        ate = params.get("ate")
        if ate:
            qs = qs.filter(data_hora__date__lte=ate)
        return qs

    def perform_create(self, serializer):
        caso = serializer.validated_data["caso"]
        if papel_no_caso(self.request.user, caso) is None:
            raise PermissionDenied(
                "Apenas participantes do caso podem agendar reuniões."
            )
        reuniao = serializer.save(criado_por=self.request.user)
        # Participantes = time do caso (criador + especialistas do destino) +
        # quem agendou. Se o cliente enviou participantes, eles são mantidos.
        reuniao.participantes.add(*participantes_do_caso(caso))
        reuniao.participantes.add(self.request.user)

        # S6-02: agendar move o caso para AGUARDANDO_REUNIAO (auditado).
        caso = reuniao.caso
        if caso.estado == Caso.Estado.EM_DISCUSSAO:
            caso._autor = self.request.user
            caso._motivo = f"Reunião agendada para {reuniao.data_hora:%d/%m/%Y %H:%M}."
            caso.estado = Caso.Estado.AGUARDANDO_REUNIAO
            caso.save()

        # S7: cria o evento no Google Calendar (best-effort).
        google_sync.sincronizar_criacao(reuniao, self.request.user)

    def perform_update(self, serializer):
        reuniao = serializer.save()
        google_sync.sincronizar_atualizacao(reuniao, self.request.user)

    def perform_destroy(self, instance):
        event_id = instance.google_event_id
        usuario = self.request.user
        instance.delete()
        google_sync.sincronizar_cancelamento(event_id, usuario)
