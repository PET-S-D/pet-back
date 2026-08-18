# Checkpoint de Integração — Sprint 7 (S7-07)

**Objetivo:** validar que uma reunião agendada na plataforma cria um evento no
Google Calendar (com link do Meet) do organizador.

**Status:** ✅ Implementação completa e testada com mocks. **Validação contra a
API real do Google fica pendente de credenciais** (Google Cloud) — ver
`docs/integracoes/google-calendar.md` e ADR-004.

---

## O que a Sprint 7 entregou

**Backend**
- **OAuth2** completo por usuário (modelo `GoogleCredential` com refresh_token)
  e endpoints `/api/google/{status,auth-url,callback,disconnect}` (S7-01).
- Serviço `google_calendar` que cria/atualiza/cancela eventos com
  `conferenceData` (**Google Meet**); o link volta para o front (S7-04).
- **Sincronização** best-effort ao agendar/editar/cancelar (`google_sync`):
  falha da API ou conta não conectada **não bloqueia** o agendamento (S7-02).
- **Degradação graciosa:** sem `GOOGLE_CLIENT_ID/SECRET`, a integração fica
  desabilitada e a reunião segue com link manual.

**Frontend**
- Card **"Integração com Google Calendar"** no perfil: botão **Conectar**,
  status de conexão, **Desconectar**, tratamento de sucesso/erro; página de
  callback `/google/callback` que finaliza a autorização (S7-03).

**Documentação**
- `docs/integracoes/google-calendar.md`: passo a passo de criar o projeto no
  Google Cloud, escopos e variáveis de ambiente (S7-05).

**Testes**
- 9 testes com **mocks da Google API** e cenários de falha (status, callback,
  criação de evento, falha não bloqueante, sem conta) — S7-06. Suíte backend
  total: **133**.

---

## Como validar ao vivo (quando houver credenciais)

1. Configurar `GOOGLE_CLIENT_ID/SECRET/REDIRECT_URI` (ver doc de integração).
2. No perfil, "Conectar Google Calendar" e concluir o consentimento.
3. Agendar uma reunião em um caso: o evento deve aparecer no Google Calendar do
   organizador, com os participantes convidados e link do Meet.

---

## Definition of Done

- [x] Implementação (OAuth2, eventos, Meet, sincronização) + testes com mocks
- [x] Documentação de configuração
- [ ] Demo com evento real no Google Calendar — **pendente de credenciais**
