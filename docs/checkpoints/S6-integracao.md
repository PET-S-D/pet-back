# Checkpoint de Integração — Sprint 6 (S6-09)

**Objetivo:** validar o agendamento de reuniões ponta-a-ponta, incluindo a
transição de estado do caso e os lembretes automáticos.

**Status:** ✅ Aprovado (demo técnica). Integração com Google Calendar adiada
para a Sprint 7 (ver ADR-004).

---

## Fluxo validado

| # | Passo | Resultado |
|---|-------|-----------|
| 1 | Participante abre um caso EM DISCUSSÃO e clica "Agendar reunião" | ✅ modal com data/hora, duração, link e pauta |
| 2 | Confirma o agendamento | ✅ `POST /api/reunioes/` cria a reunião com o time do caso |
| 3 | Estado do caso | ✅ muda para **AGUARDANDO REUNIÃO**, auditado (autor + motivo) |
| 4 | Conflito de horário | ✅ um segundo agendamento sobreposto para o mesmo participante é rejeitado (400) |
| 5 | Agenda pessoal (perfil) | ✅ "Minhas reuniões" lista as reuniões do usuário, com filtro por período e link para o caso |
| 6 | Lembretes | ✅ tarefa Celery (beat) gera notificação + e-mail 24h e 1h antes, sem repetir |

---

## O que a Sprint 6 entregou

**Backend**
- Modelo `Reuniao` (caso, participantes M2M, data, duração, link, pauta) + CRUD
  escopado, com **validação de conflito de horário** (S6-01).
- Agendar move o caso para **AGUARDANDO_REUNIAO**, auditado (S6-02).
- **Celery + Redis** (broker) com worker e beat no docker-compose; tarefa
  periódica `verificar_lembretes` envia notificação + e-mail 24h/1h antes
  (S6-06/07). Novo tipo de notificação `LEMBRETE_REUNIAO`.
- **ADR-004** fixando a abordagem de integração com Google Calendar (OAuth2 +
  Calendar API); a POC executável fica para a Sprint 7, quando houver
  credenciais (S6-03).

**Frontend**
- Modal de **agendamento dentro do caso** e card de reuniões do caso (S6-04).
- **"Minhas reuniões"** no perfil, com filtro por período (S6-05).

**Testes**
- App `agendamento`: 16 testes (CRUD, conflito, transição, lembretes com
  Celery chamado de forma síncrona). Suíte backend total: **124**.

---

## Definition of Done

- [x] Agendamento funcional ponta-a-ponta (criar, transição, agenda, lembretes)
- [x] Testes passando no CI
