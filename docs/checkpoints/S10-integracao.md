# Checkpoint de Integração — Sprint 10 (S10-08)

**Objetivo:** deixar o produto pronto para um beta fechado com stakeholders —
responsivo, instalável (PWA), acessível e com desempenho cuidado.

**Status:** ✅ Aprovado.

---

## O que a Sprint 10 entregou

**Frontend**
- **Responsividade (S10-01):** telas adaptadas a 360px/768px — tabelas com
  scroll horizontal contido, KPIs/filtros que quebram, login que empilha, chat
  fluido; barra lateral já vira drawer com botão de menu no mobile. Rede de
  segurança global contra overflow horizontal.
- **PWA (S10-02):** `vite-plugin-pwa` com manifest (Matrici@mente, tema navy,
  standalone) e service worker fazendo precache dos assets do build —
  instalável no mobile.
- **UX/microcopia (S10-03):** revisão de textos pt-BR; `lang="pt-BR"`, meta
  description e theme-color.
- **Alto contraste (S10-06):** toggle no perfil (persistido) que aplica
  `data-contrast="alto"`, reforçando texto, bordas e foco (WCAG AA), sem tocar
  no tema padrão.

**Backend**
- **N+1 (S10-04):** `django-debug-toolbar` (só em DEBUG) para perfil de queries;
  teste `assertNumQueries` que trava regressão de N+1 na listagem de casos (as
  listagens já usam select_related/prefetch_related).
- **Cache (S10-05):** dashboards (resumo/produtividade/temporal) cacheados em
  Redis (TTL 5min) com **invalidação por versão** — um signal em
  Caso/CasoHistorico zera o cache a cada mudança.

**Testes**
- E2E (Playwright) ampliado para os principais fluxos com API mockada:
  **5/5** (login + navegação Dashboard → caso → notificações, link admin) —
  S10-07.
- Suíte backend: **162 testes**.

---

## Verificação
- Front: `npm run lint`, `npm run build` (SW + manifest gerados), `npx
  playwright test` 5/5 — todos verdes localmente.
- Back: 162 testes, black + flake8 limpos.
- (O CI do org segue indisponível; merges com verificação local, conforme
  combinado.)

## Definition of Done

- [x] Responsividade mobile das telas
- [x] PWA instalável (manifest + service worker)
- [x] Melhorias de UX / microcopia
- [x] Otimização de queries + cache
- [x] Tema de alto contraste
- [x] Suíte E2E de regressão dos principais fluxos
