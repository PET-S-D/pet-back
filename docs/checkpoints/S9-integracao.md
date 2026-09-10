# Checkpoint de Integração — Sprint 9 (S9-08)

**Objetivo:** validar o dashboard do gestor funcional — indicadores, gráficos e
exportação, alimentados pelos agregadores do backend.

**Status:** ✅ Aprovado.

---

## Demo — dashboard do gestor

Verificado em ambiente de dev (backend real + front), logado como **Helena
(GESTOR)**:

| # | Item | Resultado |
|---|------|-----------|
| 1 | Link "Relatórios" na barra lateral | ✅ visível só para GESTOR/ADMIN |
| 2 | Abre `/relatorios` | ✅ KPIs: total, abertos, encerrados, recusados, tempo médio de encerramento |
| 3 | Gráfico "Casos por estado" | ✅ barras coloridas por estado (cores do Design System) |
| 4 | Gráfico "Evolução mensal" | ✅ linha temporal (aberturas × encerramentos por mês) |
| 5 | Tabela de produtividade | ✅ casos atendidos e tempo médio de resposta por especialista |
| 6 | Filtros período/unidade | ✅ refazem as consultas ao aplicar |
| 7 | Exportar CSV / XLSX | ✅ `GET /api/relatorios/casos/export/` — CSV com cabeçalho+linhas; XLSX válido (content-type correto) |

Acesso negado corretamente: APS e ESPECIALIZADO recebem 403 nos endpoints de
relatório (dados gerenciais restritos a GESTOR/ADMIN).

---

## O que a Sprint 9 entregou

**Backend (app `relatorios`, restrito a GESTOR/ADMIN)**
- `GET /api/relatorios/resumo/` — totais, casos por estado, por unidade de
  destino, tempo médio de encerramento; filtros de/ate/unidade/perfil, com
  `aggregate`/`annotate` e `Subquery` (S9-01).
- `GET /api/relatorios/produtividade/` — casos atendidos e tempo médio de
  resposta por especialista (S9-02).
- `GET /api/relatorios/temporal/` — casos por mês (`TruncMonth`), para os
  gráficos (base da S9-05).
- `GET /api/relatorios/casos/export/?formato=csv|xlsx` — CSV em streaming
  (`StreamingHttpResponse` + `iterator()`) e XLSX (openpyxl) (S9-03).

**Frontend**
- Página `/relatorios` (Recharts): KPI cards + gráfico de casos por estado
  (S9-04), gráfico temporal + filtros interativos + tabela de produtividade
  (S9-05), botões de exportar CSV/XLSX com loading (S9-06). Link na barra
  lateral gated para GESTOR/ADMIN.

**Testes**
- 13 testes dos agregadores/export com dados sintéticos (S9-07). Suíte
  backend total: **157**.

---

## Definition of Done

- [x] Cards de total/abertos/encerrados + gráfico de casos por estado
- [x] Gráfico temporal + filtros
- [x] Exportação CSV e XLSX
- [x] Testes passando (verificação local; CI do org indisponível)
