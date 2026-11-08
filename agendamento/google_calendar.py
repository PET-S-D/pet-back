"""
Integração com o Google Calendar (S7-01/02/04).

Encapsula o fluxo OAuth2 e as operações de evento (criar/atualizar/cancelar)
com geração de link do Meet (conferenceData). As chamadas à Google API ficam
isoladas nesta camada para facilitar o mock nos testes (S7-06).

Se as credenciais do app não estiverem configuradas
(`GOOGLE_CALENDAR_ENABLED = False`), as funções de fluxo levantam
`IntegracaoNaoConfigurada`; a sincronização de eventos degrada em silêncio.
"""

from django.conf import settings
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import Flow
from googleapiclient.discovery import build


class IntegracaoNaoConfigurada(Exception):
    """Levantada quando GOOGLE_CLIENT_ID/SECRET não estão configurados."""


def _garantir_habilitado():
    if not settings.GOOGLE_CALENDAR_ENABLED:
        raise IntegracaoNaoConfigurada(
            "Integração com o Google Calendar não configurada."
        )


def _client_config():
    return {
        "web": {
            "client_id": settings.GOOGLE_CLIENT_ID,
            "client_secret": settings.GOOGLE_CLIENT_SECRET,
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
            "redirect_uris": [settings.GOOGLE_OAUTH_REDIRECT_URI],
        }
    }


def _flow():
    return Flow.from_client_config(
        _client_config(),
        scopes=settings.GOOGLE_CALENDAR_SCOPES,
        redirect_uri=settings.GOOGLE_OAUTH_REDIRECT_URI,
    )


def gerar_url_autorizacao():
    """URL para o usuário autorizar o app (com refresh_token garantido)."""
    _garantir_habilitado()
    url, _state = _flow().authorization_url(
        access_type="offline",
        include_granted_scopes="true",
        prompt="consent",
    )
    return url


def trocar_codigo_por_credencial(code):
    """Troca o `code` do callback pelas credenciais OAuth do usuário."""
    _garantir_habilitado()
    flow = _flow()
    flow.fetch_token(code=code)
    return flow.credentials


def _credenciais(cred_model):
    return Credentials(
        token=cred_model.token or None,
        refresh_token=cred_model.refresh_token,
        token_uri=cred_model.token_uri,
        client_id=settings.GOOGLE_CLIENT_ID,
        client_secret=settings.GOOGLE_CLIENT_SECRET,
        scopes=cred_model.scopes.split() if cred_model.scopes else None,
    )


def _servico(cred_model):
    return build(
        "calendar", "v3", credentials=_credenciais(cred_model), cache_discovery=False
    )


def _corpo_evento(reuniao, com_meet=True):
    presencial = reuniao.modalidade == reuniao.Modalidade.PRESENCIAL
    corpo = {
        "summary": f"Matriciamento — caso {reuniao.caso.prontuario}",
        "description": reuniao.pauta or "Reunião de matriciamento.",
        "start": {"dateTime": reuniao.data_hora.isoformat()},
        "end": {"dateTime": reuniao.fim.isoformat()},
        "attendees": [
            {"email": u.email} for u in reuniao.participantes.all() if u.email
        ],
    }
    # Presencial: usa o endereço como local do evento (sem Meet).
    if presencial and reuniao.endereco:
        corpo["location"] = reuniao.endereco
    # Online sem link manual: solicita a criação de um link do Meet.
    if com_meet and not presencial and not reuniao.link:
        corpo["conferenceData"] = {
            "createRequest": {
                "requestId": f"reuniao-{reuniao.id}",
                "conferenceSolutionKey": {"type": "hangoutsMeet"},
            }
        }
    return corpo


def criar_evento(cred_model, reuniao):
    """Cria o evento no Calendar. Retorna (event_id, meet_link)."""
    servico = _servico(cred_model)
    evento = (
        servico.events()
        .insert(
            calendarId="primary",
            body=_corpo_evento(reuniao),
            conferenceDataVersion=1,
            sendUpdates="all",
        )
        .execute()
    )
    return evento.get("id", ""), evento.get("hangoutLink", "")


def atualizar_evento(cred_model, reuniao):
    """Atualiza o evento existente (S7-02)."""
    if not reuniao.google_event_id:
        return
    servico = _servico(cred_model)
    servico.events().patch(
        calendarId="primary",
        eventId=reuniao.google_event_id,
        body=_corpo_evento(reuniao, com_meet=False),
        sendUpdates="all",
    ).execute()


def cancelar_evento(cred_model, event_id):
    """Remove o evento do Calendar (S7-02)."""
    if not event_id:
        return
    servico = _servico(cred_model)
    servico.events().delete(
        calendarId="primary", eventId=event_id, sendUpdates="all"
    ).execute()
