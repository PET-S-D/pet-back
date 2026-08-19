# Checkpoint de Integração — Sprint 8 (S8-08)

**Objetivo:** validar o **ciclo completo do caso**, do encerramento formal à
avaliação e ao relatório em PDF.

**Status:** ✅ Aprovado.

---

## Ciclo completo — verificado end-to-end (backend)

Percorrido via API contra o servidor real, com Marina (APS) e Rafael
(especialista, CAPS III Boa Vista):

| # | Passo | Resultado |
|---|-------|-----------|
| 1 | APS abre o caso | ✅ 201, estado ABERTO |
| 2 | Especialista inicia a discussão | ✅ EM_DISCUSSAO |
| 3 | Especialista tenta encerrar **sem** parecer | ✅ **400** (parecer obrigatório — S8-01) |
| 4 | Especialista encerra **com** parecer | ✅ 200, estado ENCERRADO, parecer gravado |
| 5 | Encerramento gera notificação de avaliação para a APS | ✅ notificação tipo FEEDBACK (S8-02) |
| 6 | APS envia a avaliação (nota 5 + comentário) | ✅ 201 (S8-02) |
| 7 | Download do relatório | ✅ `GET /api/casos/{id}/pdf/` → PDF (`%PDF`, identidade Matrici@mente) com dados, parecer, linha do tempo, comentários e avaliação (S8-03) |

---

## O que a Sprint 8 entregou

**Backend**
- Encerramento formal com **parecer obrigatório**, restrito ao especialista do
  destino; parecer gravado no caso (S8-01).
- Modelo **Feedback** (nota 1–5 + comentário) da APS, uma vez por caso, após o
  encerramento; notificação de solicitação de avaliação (S8-02).
- Exportação em **PDF** com identidade visual (`/api/casos/{id}/pdf/`),
  respeitando o escopo por perfil (S8-03).

**Frontend**
- Tela/modal de **encerramento com editor do parecer + preview** (S8-04).
- **Formulário de feedback** com estrelas 1–5, submissão única (S8-05).
- **Botão de download do PDF**, disponível após o encerramento (S8-06).

**Testes**
- Encerramento (parecer obrigatório / permissão), feedback (regras) e conteúdo
  do PDF validados — S8-07. Suíte backend total: **146 testes**.

---

## Definition of Done

- [x] Demo do ciclo completo de caso (criar → discutir → encerrar → avaliar → PDF)
- [x] Testes passando no CI
