# Checkpoint de Integração — Sprint 4 (S4-08)

**Objetivo:** validar as notificações fim-a-fim — a criação de um caso gera as
notificações corretas, visíveis no app e (para eventos críticos) por e-mail.

**Status:** ✅ Aprovado.

---

## Demo — criação de caso gera notificações corretas

Percorrido em ambiente de dev (backend real + front), com o especialista
`esp@test.com` (unidade CAPS III Boa Vista, `receber_emails=True`):

| # | Passo | Resultado |
|---|-------|-----------|
| 1 | APS cria um caso destinado à unidade do especialista | ✅ `POST /api/casos/` 201 |
| 2 | Signal de evento (S4-02) gera notificação | ✅ `Notificacao` tipo `CASO_CRIADO` para os especialistas do destino (o criador não recebe) |
| 3 | Especialista faz login | ✅ **sino** no topo com badge de não lidas |
| 4 | Abre o sino | ✅ dropdown com "Novo caso PRT-… encaminhado para a sua unidade" (não lida em destaque) + "Marcar todas como lidas" + "Ver todas" |
| 5 | Abre "Ver todas" | ✅ página `/notificacoes` com filtro Todas/Não lidas/Lidas, contagem e paginação |
| 6 | Evento crítico (caso criado) com opt-in de e-mail | ✅ e-mail enviado para o especialista (backend de console em dev): assunto "Novo caso de matriciamento", corpo texto + HTML com identidade Matrici@mente |

Escopo de destinatário confirmado: notificações vão para os participantes
certos (especialistas do destino na criação; participantes exceto o autor em
transições/comentários).

---

## Componentes entregues na Sprint 4

| Task | Entrega |
|------|---------|
| S4-01 | Modelo `Notificacao` + `GET /api/notificacoes/` (paginado, `?lida=`), `PATCH` marcar lida, `POST /marcar-todas-lidas/` |
| S4-02 | Signals geram notificação em criação / transição / comentário, com destinatários por regra |
| S4-03 | ADR `docs/adr/0001-notificacoes-tempo-real.md`: adotado **polling 30s** no MVP; Django Channels/WebSocket adiado (com gatilhos de reavaliação) |
| S4-04 | Sino no header: badge de não lidas, últimas 10, polling 30s, acessível (teclado/aria) |
| S4-05 | Página `/notificacoes`: lista paginada, filtro lida/não lida, clique navega para o caso |
| S4-06 | E-mail para eventos críticos (CASO_CRIADO e transições RECUSADO/ENCERRADO), SMTP via env, opt-in por usuário (`receber_emails`), template HTML com identidade |
| S4-07 | Cobertura de testes dos gatilhos (API + signals + e-mail) |

---

## Contrato OpenAPI

`openapi.json` atualizado com os endpoints de notificações e o campo
`receber_emails` no usuário. Disponível em `/api/schema/` e `/api/docs/`.

---

## Cobertura automatizada

- Backend: **95 testes** (contas, casos, notificações — API, signals, e-mail) — verdes no CI
- Front: E2E de login verde (mocks de casos e notificações)

---

## Decisões e observações

- **Tempo real:** polling adotado no MVP (ver ADR S4-03). WebSocket fica para
  quando o custo se justificar (candidato natural: chat da Sprint 5).
- **E-mail opt-in:** `receber_emails` tem default `False` — o usuário precisa
  habilitar. Em dev, o backend de console apenas imprime o e-mail no log.

## Definition of Done

- [x] Demo com criação de caso gerando notificações corretas
- [x] Testes passando no CI
