# ADR-004 — Integração com Google Calendar

**Status:** Aceito (decisão de abordagem; POC executável adiada para a Sprint 7)
**Data:** Sprint 6

## Contexto

As reuniões de matriciamento (S6-01) precisam, idealmente, aparecer na agenda
do Google Calendar dos participantes e gerar um link de videochamada (Meet).
O spike (S6-03) avaliou como integrar.

A execução de uma POC **funcional** exige credenciais reais do Google Cloud
(projeto OAuth, `client_id`/`client_secret`, tela de consentimento e escopos
aprovados) — que não estão disponíveis no ambiente atual. Portanto, este ADR
fixa a **abordagem** para quando as credenciais forem provisionadas
(Sprint 7 — integração em produção).

## Decisão

Adotar **OAuth 2.0 (Authorization Code)** por usuário, com a **Google Calendar
API v3**:

- **Conexão da conta:** o usuário autoriza o app uma vez (fluxo OAuth). O
  backend guarda o `refresh_token` por usuário (cifrado) e renova o
  `access_token` sob demanda. Escopo mínimo: `calendar.events`.
- **Ao agendar (S6-01):** criar um evento no calendário do organizador com os
  participantes como convidados e `conferenceData` para gerar o link do Meet;
  guardar o `event_id` e o `hangoutLink` na `Reuniao`.
- **Sincronização:** atualização/cancelamento da reunião reflete no evento
  (best-effort); leitura reversa fica para depois.
- **Bibliotecas:** `google-auth`, `google-auth-oauthlib`,
  `google-api-python-client`.
- **Degradação graciosa:** enquanto a conta Google não estiver conectada, o
  campo `link` da reunião continua manual (já suportado hoje). A integração é
  um "plus", não um bloqueio para agendar.

## Alternativas consideradas

- **Service Account com domain-wide delegation:** bom para Google Workspace
  corporativo, mas pressupõe um domínio gerido; menos flexível para contas
  variadas dos profissionais. Reavaliar se o piloto rodar sob um Workspace.
- **Apenas link manual (sem Google):** já é o comportamento atual (`Reuniao.link`).
  Suficiente para o MVP, mas não integra à agenda pessoal.
- **CalDAV genérico:** cobre mais provedores, porém mais complexo e sem Meet.

## Consequências

- O modelo `Reuniao` receberá, na Sprint 7, campos como `google_event_id` e
  `link` (já existe) preenchido automaticamente com o Meet.
- Será preciso um fluxo de "Conectar conta Google" no front (S7-03) e o
  armazenamento seguro dos tokens (débito de segurança a tratar com o restante
  do endurecimento — ver backlog de LGPD/segurança).
- POC executável e testes com mocks da Google API ficam para a Sprint 7
  (S7-01/02/06), quando houver credenciais.
