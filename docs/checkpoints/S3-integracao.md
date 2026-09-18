# Checkpoint de Integração — Sprint 3 (S3-09)

**Objetivo:** validar o fluxo completo de discussão de um caso, ponta-a-ponta,
com os dois perfis (APS e ESPECIALIZADO) interagindo.

**Status:** ✅ Aprovado (demo técnica). Validação com usuário-piloto: pendente
de agendamento com o profissional clínico.

---

## Demo end-to-end com 2 perfis

Percorrido em ambiente de dev (backend real + front), com Marina (APS,
UBS Vila Nova) e Rafael (ESPECIALIZADO, CAPS III Boa Vista):

| # | Ator | Ação | Resultado |
|---|------|------|-----------|
| 1 | APS | Abre o caso destinado ao CAPS | ✅ estado ABERTO |
| 2 | ESPECIALIZADO | Abre o detalhe → vê ações contextuais do estado | ✅ "Marcar reunião / Solicitar complemento / Encerrar caso" |
| 3 | ESPECIALIZADO | "Solicitar complemento" → modal com **motivo obrigatório** | ✅ estado → AGUARDANDO_COMPLEMENTO |
| 4 | — | Linha do tempo | ✅ transição registrada com **motivo** e autor (Rafael) |
| 5 | ESPECIALIZADO | Comenta na discussão | ✅ comentário aparece na timeline (reativo), com autor e horário |
| 6 | APS | (participante) responde ao complemento → "Retomar discussão" | ✅ estado volta a EM_DISCUSSAO |

As ações são recalculadas a cada mudança de estado — só aparecem as transições
válidas para o papel do usuário no estado atual.

---

## O que a Sprint 3 entregou

**Backend**
- `POST /api/casos/{id}/transicao/` — máquina de estados com matriz por papel
  (especialista do destino × criador); 403 em transição inválida; motivo
  obrigatório em recusa e pedido de complemento; tudo auditado (S3-01).
- Modelo `Comentario` + `GET/POST /api/casos/{id}/comentarios/`, restrito aos
  participantes no POST (S3-02).
- Solicitar complemento (S3-03) e recusar (S3-04) são casos da máquina de
  estados genérica — não viraram endpoints separados de propósito (um endpoint
  de transição uniforme é mais simples e consistente).
- Suíte de casos: **56 testes** (transições felizes/negadas e auditoria — S3-08).

**Frontend**
- Linha do tempo unificada (histórico de estados + comentários) com ícone/cor
  por tipo de evento (S3-05).
- Área de comentários com input reativo, visível só aos participantes (S3-06).
- Botões de ação contextuais filtrados por estado e papel, com modal de
  confirmação e campo de motivo quando aplicável (S3-07).

---

## Bugs

Nenhum bug em aberto ao fechar o checkpoint.

## Definition of Done

- [x] Demo end-to-end com 2 perfis
- [ ] Validação com usuário-piloto — **pendente** (agendar sessão com o
      profissional clínico; roteiro já preparado por esta demo)
- [x] Testes passando no CI
