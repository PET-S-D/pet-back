# Checkpoint de Integração — Sprint 5 (S5-08)

**Objetivo:** validar o chat em tempo real de um caso, com dois usuários
trocando mensagens simultaneamente.

**Status:** ✅ Aprovado (demo técnica).

---

## Demo — 2 usuários trocando mensagens

Verificado contra o servidor real (Daphne/ASGI + Redis como channel layer),
com dois WebSockets abertos ao mesmo tempo no caso 7 (Marina/APS ↔ Rafael/
especialista do CAPS III Boa Vista):

| # | Ação | Resultado |
|---|------|-----------|
| 1 | APS e ESPECIALIZADO abrem o WebSocket do caso | ✅ ambos conectam (só participantes) |
| 2 | APS envia "Olá Rafael, pode avaliar este caso?" | ✅ entregue ao especialista **sem refresh** (broadcast) |
| 3 | ESPECIALIZADO responde | ✅ entregue à APS em tempo real |
| 4 | APS começa a digitar | ✅ especialista recebe o evento **"digitando…"** (não ecoa para o próprio autor) |
| 5 | Mensagens persistidas | ✅ gravadas via modelo `Mensagem` (S5-01), o autor já entra em `lida_por` |

Observação: o autor também recebe o broadcast da própria mensagem (é como o
grupo funciona); o front deduplica por `id`, então não há mensagem repetida na
tela.

---

## O que a Sprint 5 entregou

**Backend**
- Modelo `Mensagem` (caso, autor, texto, `lida_por`, created_at) + endpoints
  REST `GET/POST /api/casos/{id}/mensagens/` e `marcar-lidas/` (S5-01).
- **Django Channels + Redis** como channel layer; `daphne` serve ASGI (S5-03).
- `ChatConsumer` (WebSocket `ws/casos/{id}/chat/`): auth JWT no handshake,
  routing por caso, broadcast para os participantes; evento `typing` (S5-02).

**Frontend**
- Hook `useCasoChat`: histórico (REST) + WebSocket com **reconexão por backoff
  exponencial**; trata mensagens e "digitando" (S5-05/06).
- Componente `CasoChat` no detalhe do caso: lista com scroll, bolhas
  próprio×outro, envio via Enter, indicador de conexão e de digitação;
  visível só aos participantes (S5-04).

**Testes**
- 5 testes de WebSocket com `channels-testing` + `InMemoryChannelLayer`
  (conexão/permissão, broadcast, persistência, typing) — S5-07.
- Suíte backend total: **108 testes**.

---

## Decisão relacionada

A adoção de WebSocket (antes adiada no ADR-003, que optou por polling nas
notificações) se justificou aqui pela natureza do chat (interação síncrona).
Notificações seguem em polling; o chat usa WebSocket.

## Definition of Done

- [x] Demo com 2 usuários trocando mensagens simultâneas
- [x] Testes passando no CI
