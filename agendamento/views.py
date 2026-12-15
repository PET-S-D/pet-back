from django.shortcuts import get_object_or_404
from django.utils.dateparse import parse_datetime
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from casos.models import Caso
from casos.transitions import papel_no_caso

from . import google_sync
from .models import Reuniao
from .serializers import ReuniaoSerializer, participantes_do_caso
from .sugestoes import fora_disponibilidade, sugerir_slots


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

    def _caso_participante(self, caso_id):
        """Obtém o caso garantindo que o usuário é participante dele."""
        caso = get_object_or_404(Caso, pk=caso_id)
        if papel_no_caso(self.request.user, caso) is None:
            raise PermissionDenied("Você não participa deste caso.")
        return caso

    @action(detail=True, methods=["get"], url_path="ics")
    def ics(self, request, pk=None):
        """Exporta a reunião como arquivo .ics (adicionar à agenda pessoal)."""
        from datetime import timedelta, timezone as _tz

        from django.http import HttpResponse
        from django.utils import timezone as _dj_tz

        reuniao = self.get_object()  # queryset já restringe aos participantes
        fmt = "%Y%m%dT%H%M%SZ"
        # Converte para UTC antes de formatar com sufixo "Z" (senão o horário
        # cairia no fuso errado no calendário do usuário).
        inicio = reuniao.data_hora.astimezone(_tz.utc)
        fim = inicio + timedelta(minutes=reuniao.duracao_minutos or 30)
        agora = _dj_tz.now().astimezone(_tz.utc)
        local = reuniao.endereco or reuniao.link or ""

        def _esc(texto):
            return (
                str(texto or "")
                .replace("\\", "\\\\")
                .replace(";", "\\;")
                .replace(",", "\\,")
                .replace("\n", "\\n")
            )

        linhas = [
            "BEGIN:VCALENDAR",
            "VERSION:2.0",
            "PRODID:-//Matricimente//Reuniao//PT-BR",
            "BEGIN:VEVENT",
            f"UID:reuniao-{reuniao.id}@matriciamente",
            f"DTSTAMP:{agora.strftime(fmt)}",
            f"DTSTART:{inicio.strftime(fmt)}",
            f"DTEND:{fim.strftime(fmt)}",
            # Sem CPF/prontuário: o .ics vai para calendário externo (LGPD —
            # minimização). Identifica o caso só pelo id interno.
            f"SUMMARY:{_esc('Reunião de matriciamento')}",
            f"X-CASO-ID:{reuniao.caso_id}",
            f"LOCATION:{_esc(local)}",
            f"DESCRIPTION:{_esc(reuniao.pauta)}",
            "END:VEVENT",
            "END:VCALENDAR",
        ]
        resp = HttpResponse(
            "\r\n".join(linhas), content_type="text/calendar; charset=utf-8"
        )
        resp["Content-Disposition"] = f'attachment; filename="reuniao-{reuniao.id}.ics"'
        return resp

    @action(detail=False, methods=["get"], url_path="sugestoes")
    def sugestoes(self, request):
        """
        Sugere horários ideais para a reunião do caso (fase 2).

        Params: ?caso=<id>&duracao=<min>. Retorna slots em que todos os
        participantes que declararam disponibilidade estão livres e sem
        conflito, nos próximos dias.
        """
        caso = self._caso_participante(request.query_params.get("caso"))
        try:
            duracao = int(request.query_params.get("duracao", 30))
        except (TypeError, ValueError):
            duracao = 30
        slots = sugerir_slots(caso, duracao)
        participantes = [
            {"id": p.id, "nome": p.get_full_name() or p.username}
            for p in participantes_do_caso(caso)
        ]
        return Response(
            {
                "sugestoes": [s.isoformat() for s in slots],
                "participantes": participantes,
            }
        )

    @action(detail=False, methods=["get"], url_path="checar-horario")
    def checar_horario(self, request):
        """
        Checa um horário proposto: aponta participantes fora da própria
        disponibilidade (para negociação). Params: ?caso&data_hora&duracao.
        """
        caso = self._caso_participante(request.query_params.get("caso"))
        inicio = parse_datetime(request.query_params.get("data_hora", ""))
        if inicio is None:
            return Response({"detail": "data_hora inválida."}, status=400)
        try:
            duracao = int(request.query_params.get("duracao", 30))
        except (TypeError, ValueError):
            duracao = 30
        nomes = fora_disponibilidade(caso, inicio, duracao)
        return Response({"fora_disponibilidade": nomes})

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

        # Notifica os participantes (exceto quem agendou) da reunião marcada.
        from notificacoes.models import Notificacao

        payload = {
            "reuniao_id": reuniao.id,
            "caso_id": caso.id,
            "data_hora": reuniao.data_hora.isoformat(),
        }
        destinatarios = [
            u for u in reuniao.participantes.all() if u != self.request.user
        ]
        Notificacao.objects.bulk_create(
            [
                Notificacao(
                    destinatario=u,
                    tipo=Notificacao.Tipo.REUNIAO_AGENDADA,
                    payload=payload,
                )
                for u in destinatarios
            ]
        )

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
        from notificacoes.models import Notificacao

        event_id = instance.google_event_id
        usuario = self.request.user
        # Captura antes de apagar: notifica os participantes (menos quem cancelou).
        payload = {
            "reuniao_id": instance.id,
            "caso_id": instance.caso_id,
            "data_hora": instance.data_hora.isoformat(),
        }
        destinatarios = [u for u in instance.participantes.all() if u != usuario]
        instance.delete()
        Notificacao.objects.bulk_create(
            [
                Notificacao(
                    destinatario=u,
                    tipo=Notificacao.Tipo.REUNIAO_CANCELADA,
                    payload=payload,
                )
                for u in destinatarios
            ]
        )
        google_sync.sincronizar_cancelamento(event_id, usuario)
