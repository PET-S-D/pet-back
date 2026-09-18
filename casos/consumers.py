"""
Consumer WebSocket do chat de um caso (S5-02).

Cada caso tem um grupo (`caso_chat_<id>`). Só participantes (criador APS ou
especialista da unidade de destino) conseguem conectar; mensagens são
persistidas e transmitidas (broadcast) para todos os conectados do grupo.
"""

import json

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncWebsocketConsumer

from .models import Caso, Mensagem
from .serializers import MensagemSerializer
from .transitions import papel_no_caso


class ChatConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        self.user = self.scope.get("user")
        self.caso_id = self.scope["url_route"]["kwargs"]["caso_id"]

        if not self.user or not self.user.is_authenticated:
            await self.close(code=4001)  # não autenticado
            return

        if not await self._eh_participante():
            await self.close(code=4003)  # sem acesso ao caso
            return

        self.group = f"caso_chat_{self.caso_id}"
        await self.channel_layer.group_add(self.group, self.channel_name)
        await self.accept()

    async def disconnect(self, code):
        if hasattr(self, "group"):
            await self.channel_layer.group_discard(self.group, self.channel_name)

    async def receive(self, text_data=None, bytes_data=None):
        try:
            data = json.loads(text_data or "{}")
        except json.JSONDecodeError:
            return

        tipo = data.get("tipo", "mensagem")

        if tipo == "typing":
            # Indicador "digitando..." (S5-06): apenas repassa aos demais.
            await self.channel_layer.group_send(
                self.group,
                {
                    "type": "chat.typing",
                    "autor_id": self.user.id,
                    "autor_nome": self.user.get_full_name(),
                    "channel": self.channel_name,
                },
            )
            return

        texto = (data.get("texto") or "").strip()
        if not texto:
            return
        mensagem = await self._salvar_mensagem(texto)
        await self.channel_layer.group_send(
            self.group, {"type": "chat.mensagem", "mensagem": mensagem}
        )

    # ── Handlers de eventos do grupo ─────────────────────────────────────

    async def chat_mensagem(self, event):
        await self.send(
            text_data=json.dumps({"tipo": "mensagem", "mensagem": event["mensagem"]})
        )

    async def chat_typing(self, event):
        # Não ecoa o evento de volta para quem está digitando.
        if event.get("channel") == self.channel_name:
            return
        await self.send(
            text_data=json.dumps(
                {
                    "tipo": "typing",
                    "autor_id": event["autor_id"],
                    "autor_nome": event["autor_nome"],
                }
            )
        )

    # ── Acesso ao banco (sync → async) ───────────────────────────────────

    @database_sync_to_async
    def _eh_participante(self):
        try:
            caso = Caso.objects.select_related("unidade_destino", "criador").get(
                pk=self.caso_id
            )
        except Caso.DoesNotExist:
            return False
        return papel_no_caso(self.user, caso) is not None

    @database_sync_to_async
    def _salvar_mensagem(self, texto):
        caso = Caso.objects.get(pk=self.caso_id)
        mensagem = Mensagem.objects.create(caso=caso, autor=self.user, texto=texto)
        mensagem.lida_por.add(self.user)
        return MensagemSerializer(mensagem).data
