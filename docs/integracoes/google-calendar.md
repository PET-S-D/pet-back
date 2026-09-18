# Integração com o Google Calendar

Guia de configuração da integração (S7). Enquanto as variáveis abaixo não
estiverem definidas, a integração fica **desabilitada** e o agendamento
continua funcionando com link manual — nada quebra.

## Visão geral

- Cada usuário conecta a própria conta Google (OAuth 2.0, Authorization Code).
- Ao agendar uma reunião, o backend cria um evento no Google Calendar do
  organizador, com os participantes como convidados e um link do **Google Meet**
  (`conferenceData`). Atualizar/cancelar a reunião sincroniza o evento.
- Escopo usado: `https://www.googleapis.com/auth/calendar.events`.

## 1. Criar o projeto no Google Cloud

1. Acesse <https://console.cloud.google.com/> e crie um **projeto** (ou use um
   existente).
2. Em **APIs e serviços → Biblioteca**, habilite a **Google Calendar API**.
3. Em **APIs e serviços → Tela de permissão OAuth**:
   - Tipo de usuário: **Externo** (ou Interno, se for um Google Workspace).
   - Preencha nome do app, e-mail de suporte e domínios.
   - Em **Escopos**, adicione `.../auth/calendar.events`.
   - Em **Usuários de teste**, adicione os e-mails que vão testar (enquanto o
     app estiver em modo de teste).
4. Em **APIs e serviços → Credenciais → Criar credenciais → ID do cliente OAuth**:
   - Tipo: **Aplicativo da Web**.
   - **URIs de redirecionamento autorizados:** adicione a URL de callback do
     front, por exemplo `http://localhost:5173/google/callback` (dev) e a URL
     de produção equivalente.
   - Anote o **Client ID** e o **Client Secret**.

## 2. Configurar o backend

Defina as variáveis de ambiente (ex.: no `.env`):

```env
GOOGLE_CLIENT_ID=xxxxxxxx.apps.googleusercontent.com
GOOGLE_CLIENT_SECRET=xxxxxxxx
GOOGLE_OAUTH_REDIRECT_URI=http://localhost:5173/google/callback
```

- `GOOGLE_OAUTH_REDIRECT_URI` deve ser **idêntica** a uma das URIs de
  redirecionamento cadastradas no Google Cloud.
- Com `GOOGLE_CLIENT_ID` e `GOOGLE_CLIENT_SECRET` definidos,
  `GOOGLE_CALENDAR_ENABLED` passa a `True` automaticamente.

## 3. Fluxo de conexão (usuário)

1. No **Perfil**, o usuário clica em **"Conectar Google Calendar"**.
2. O front chama `GET /api/google/auth-url/` e redireciona o navegador para a
   tela de consentimento do Google.
3. O Google redireciona de volta para `GOOGLE_OAUTH_REDIRECT_URI` com um `code`.
4. A página `/google/callback` do front envia o `code` para
   `POST /api/google/callback/`, que troca o código por tokens e salva o
   `refresh_token` do usuário.
5. `GET /api/google/status/` passa a retornar `{ conectado: true }`.

## Endpoints

| Método | Rota | Descrição |
|--------|------|-----------|
| GET  | `/api/google/status/` | `{ habilitado, conectado }` |
| GET  | `/api/google/auth-url/` | URL de autorização (400 se não habilitado) |
| POST | `/api/google/callback/` | troca `{ code }` por credenciais |
| POST | `/api/google/disconnect/` | remove a conexão |

## Observações de segurança

- O `refresh_token` é armazenado por usuário. Antes de produção, cifrar o campo
  e revisar a retenção (ver backlog de LGPD/segurança).
- Peça `access_type=offline` e `prompt=consent` (já configurado) para garantir o
  `refresh_token`.
