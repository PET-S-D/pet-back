from django.urls import re_path

from .consumers import ChatConsumer

websocket_urlpatterns = [
    re_path(r"^ws/casos/(?P<caso_id>\d+)/chat/$", ChatConsumer.as_asgi()),
]
