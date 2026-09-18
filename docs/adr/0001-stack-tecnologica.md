# ADR-001 — Stack tecnológica

**Status:** Aceito
**Data:** 2026-07 (Sprint 0, registrado retroativamente na organização do backlog)

## Contexto

O Matrici@mente é um sistema web de matriciamento em saúde: profissionais da
Atenção Primária (APS) abrem casos e discutem a conduta com especialistas
(CAPS, ambulatório). O produto precisa de:

- uma API com regras de permissão por perfil e trilha de auditoria (LGPD);
- telas web responsivas para os fluxos de caso, discussão e notificações;
- um ciclo de entrega com CI, testes e revisão por PR;
- baixo custo operacional (projeto acadêmico/piloto, equipe pequena).

## Decisão

**Backend:** Python + **Django** com **Django REST Framework (DRF)**.
- ORM maduro, `migrations`, admin pronto e `signals` (usados na auditoria e nas
  notificações). DRF entrega serialização, viewsets e permissões de forma
  padronizada.
- Autenticação por JWT com `djangorestframework-simplejwt` (ver ADR-002).
- Contrato de API documentado com **drf-spectacular** (`/api/schema`, `/api/docs`).

**Banco de dados:** **PostgreSQL** (via Docker no dev).

**Frontend:** **React** + **Vite**, JavaScript, com **React Router**.
- Design System próprio em **CSS Modules** + tokens (sem framework de UI), para
  controle total do visual e baixo peso.
- Testes E2E com **Playwright**.

**Infra/dev:** **Docker Compose** para o Postgres local; **GitHub Actions** para
CI (lint + testes + build) em ambos os repositórios; qualidade de código com
**black + flake8** (back) e **ESLint + Prettier** (front); fluxo de branch → PR
→ CI → merge em `develop`.

## Alternativas consideradas

- **FastAPI (back):** ótimo para APIs, mas exigiria montar à mão o que o Django
  já entrega (admin, ORM, auth, migrations). Descartado pela produtividade.
- **Next.js (front):** SSR não é necessário para um app interno autenticado;
  Vite + React entrega DX rápida e build simples.
- **Biblioteca de componentes (shadcn/MUI):** avaliada; optou-se por um DS
  próprio leve em CSS Modules para não acoplar a uma lib e manter a identidade.

## Consequências

- Base coesa e produtiva; o time trabalha em um só ecossistema Python no back.
- O DS próprio dá liberdade visual, ao custo de escrever mais CSS (mitigado por
  tokens e componentes reutilizáveis).
- Escolhas de tempo real (WebSocket) ficam para quando o custo se justificar
  (ver ADR-003).
