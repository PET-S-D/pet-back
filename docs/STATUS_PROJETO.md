# Matrici@mente — Status do Projeto

> **Sistema de Matriciamento em Saúde** — plataforma web para discussão de casos
> entre Atenção Primária (APS) e serviços Especializados, com agendamento,
> chat em tempo real, relatórios gerenciais e integração com Google Calendar.
>
> **Data deste relatório:** 17/09/2026
> **Repositórios:** `pet-back` (Django + DRF) · `pet-front` (React + Vite)
> **Backlog:** GitHub org `PET-S-D` — 97 issues fechadas · 21 abertas

---

## 1. Visão geral

| Indicador | Valor |
|---|---|
| Sprints concluídas | **S0 → S11 + GEO-A + GEO-B (14)** |
| Sprints restantes | **S12 (1 sprint)** |
| Issues fechadas | **111** (+ Geo A/B entregues) |
| Issues abertas (backlog) | **7** (S12: infra/UAT/deploy) |
| Progresso (por issues) | **~94%** |
| Testes backend | **162** (verdes localmente) |
| Testes E2E frontend | **5/5** (Playwright, API mockada) |

**Estado:** produto funcionalmente completo para um **beta fechado**. O que resta
(S11–S12) é **endurecimento** (LGPD, segurança, observabilidade) e **entrada em
produção** (deploy, UAT, manuais, handoff).

---

## 2. O que já está feito

### Fundação (S0–S1)
- **Stack e infraestrutura de dev:** Django + DRF, React + Vite, Docker Compose,
  Postgres, Redis. ADRs registradas (`docs/adr/`).
- **Autenticação JWT** (SimpleJWT) com usuário customizado e 4 perfis:
  **APS, ESPECIALIZADO, GESTOR, ADMIN**. Login funcional ponta a ponta.
- **Permissões por perfil** (IsAPS, IsGestorOuAdmin, etc.).

### Núcleo de casos (S2–S4)
- **CRUD de casos** de matriciamento (prontuário, unidade de origem/destino,
  descrição).
- **Máquina de estados** do caso: `ABERTO → EM_DISCUSSAO → AGUARDANDO_REUNIAO →
  AGUARDANDO_COMPLEMENTO → ENCERRADO / RECUSADO`, com regras de transição por
  papel e motivo obrigatório em certos estados.
- **Trilha de auditoria** (`CasoHistorico`) automática via signals — quem, quando,
  de/para qual estado, motivo.
- **Comentários / discussão** no caso.
- **Notificações** (in-app) por eventos do caso.

### Colaboração em tempo real (S5)
- **Chat por caso** com Django Channels + Redis (WebSocket), autenticação JWT no
  handshake, reconexão automática com backoff e indicador de "digitando".

### Agendamento (S6)
- **Reuniões** vinculadas ao caso (CRUD), validação de **conflito de horário**,
  participantes automáticos do caso, transição do caso para `AGUARDANDO_REUNIAO`.

### Integração Google Calendar (S7)
- **OAuth2** com Google, criação/atualização/cancelamento de eventos + link do
  **Google Meet**, degradação graciosa quando não configurado, testes com mock.
- ⚠️ **Verificação ao vivo pendente** de credenciais Google Cloud fornecidas pela
  usuária (código e testes prontos).

### Encerramento e feedback (S8)
- **Parecer final** obrigatório ao encerrar o caso.
- **Feedback em estrelas** + comentário do solicitante.
- **Exportação do caso em PDF**.

### Relatórios e dashboards gerenciais (S9)
- **Resumo** (totais, por estado, por unidade, tempo médio de encerramento).
- **Produtividade** por profissional especializado.
- **Série temporal** (casos por mês).
- **Exportação CSV/XLSX** (streaming).
- **Dashboard do Gestor** no front (KPIs + gráficos Recharts).
- Acesso restrito a **GESTOR/ADMIN**.

### Responsivo, PWA e UX (S10)
- **Responsividade mobile** (360px/768px), sidebar vira drawer.
- **PWA instalável** (manifest + service worker).
- **Tema de alto contraste** (WCAG AA, toggle no perfil).
- **Otimização de queries** (guardas de N+1) + **cache Redis** dos dashboards com
  invalidação automática.
- **Suíte E2E** de regressão dos fluxos principais.

### Qualidade e documentação (transversal)
- **Design system** com tokens únicos (`tokens.css`), CSS Modules.
- **OpenAPI/Swagger** (`/api/docs/`).
- **ADRs** (4) e **checkpoints de integração** (S2–S10) escritos.
- Fluxo de trabalho: branch → verificação local (black/flake8/tests · lint/build/e2e)
  → PR → squash-merge.

---

## 3. O que falta

> **Ordem de execução:** S11 → **GEO-A → GEO-B** → S12. O track Geo entra
> **antes do UAT (S12-03)** para ser testado com usuários reais.


### Sprint 11 — LGPD, Segurança e Observabilidade ✅ **CONCLUÍDA**
> Entregue e mergeada em `develop` (back + front). Checkpoint:
> `docs/checkpoints/S11-integracao.md`. 191 testes back · E2E 8/8 (com axe-core).
> Issues #98–106 fechadas. Ativação plena (HTTPS, cron de backup, Sentry DSN,
> teste de carga real) depende do ambiente de produção (S12).

| # | Tarefa | Tipo |
|---|---|---|
| S11-01 | Auditoria LGPD completa | BE |
| S11-02 | Política de retenção e anonimização de casos antigos | BE |
| S11-03 | Rate limiting nos endpoints sensíveis | BE |
| S11-04 | Backups automáticos do Postgres | INFRA |
| S11-05 | Observabilidade: logs estruturados + Sentry | INFRA |
| S11-06 | Testes de carga (Locust ou k6) | INFRA |
| S11-07 | Auditoria de acessibilidade (axe-core) + correções | FE |
| S11-08 | Política de Privacidade e Termos de Uso | DOC |
| S11-09 | Checkpoint S11: pronto para UAT | INFRA |

### Track GEO — Georreferenciamento das Unidades (novo, ~17 issues a criar)

**Decisões travadas:** por ora **apenas link do Maps** (colado à mão, sem
geocoding); `latitude`/`longitude` ficam no modelo como **opcionais** (habilitam
mapa/proximidade no futuro); mapa via **Leaflet + OpenStreetMap** (grátis, sem
chave de API). Dados abastecidos **manualmente** por ADMIN/GESTOR.

#### Sprint GEO-A — Diretório de Unidades (MVP, só link) ✅ **CONCLUÍDA**
> Entregue e mergeada em `develop` (back + front). Checkpoint:
> `docs/checkpoints/GEO-A-integracao.md`. 172 testes back · E2E 6/6.

| # | Tarefa | Tipo | Status |
|---|---|---|---|
| GEO-A1 | Migração: campos geo em `Unidade` (endereço, município/uf, cep, `maps_url`, lat/lng opcionais, telefone, horário, `ativa`) | BE | ✅ |
| GEO-A2 | CRUD unidades (ADMIN/GESTOR) + validação de `maps_url` | BE | ✅ |
| GEO-A3 | Endpoint `GET /api/auth/unidades/` com filtro (tipo, município, busca, ativa) | BE | ✅ |
| GEO-A4 | Página **Diretório de Unidades** (lista + filtros + "Abrir no Maps") | FE | ✅ |
| GEO-A5 | Card da unidade destino na tela do caso (endereço + link) | FE | ✅ |
| GEO-A6 | Link do Maps no local da reunião | FE | ✅ |
| GEO-A7 | Testes (API filtros/permissão) + E2E diretório | FS | ✅ |
| GEO-A8 | Checkpoint GEO-A | DOC | ✅ |

#### Sprint GEO-B — Mapa e Inteligência Espacial ✅ **CONCLUÍDA**
> Entregue e mergeada em `develop` (back + front). Checkpoint:
> `docs/checkpoints/GEO-B-integracao.md`. 184 testes back · E2E 6/6 · Leaflet+OSM.
> **Uso pleno depende de latitude/longitude cadastradas nas unidades.**

| # | Tarefa | Tipo | Status |
|---|---|---|---|
| GEO-B1 | Cálculo de distância (haversine) | BE | ✅ |
| GEO-B2 | Endpoint unidades mais próximas da origem | BE | ✅ |
| GEO-B3 | Sugestão de unidade por proximidade ao abrir caso | FE | ✅ |
| GEO-B4 | **Mapa da rede** (Leaflet + OSM, cor por tipo, popup com link) | FE | ✅ |
| GEO-B5 | Relatório geográfico: casos por município + mapa | FS | ✅ |
| GEO-B6 | Filtro por município nos relatórios | FS | ✅ |
| GEO-B7 | Export PDF do diretório de unidades | BE | ✅ |
| GEO-B8 | Testes (distância, proximidade, relatório geo) | FS | ✅ |
| GEO-B9 | Checkpoint GEO-B | DOC | ✅ |

### Sprint 12 — Produção, UAT e Handoff (parcial)
> **Feito (código/docs):** manuais APS/ESP/GESTOR/ADMIN + runbook (S12-06→10,
> #112–116 fechadas); config de produção adiantada (CORS/ALLOWED_HOSTS via env,
> WhiteNoise + collectstatic, `.env.example` completo, gunicorn/whitenoise nos
> requisitos). Bug de refresh de token corrigido.
>
> **Falta (depende de infra/pessoas):** provisionar produção, deploy contínuo,
> deploy+smoke, UAT com usuários reais e ajustes pós-UAT, checkpoint final.

| # | Tarefa | Tipo |
|---|---|---|
| S12-01 | Ambiente de produção provisionado | INFRA |
| S12-02 | Pipeline de deploy contínuo | INFRA |
| S12-03 | UAT assistido com usuários reais | FS |
| S12-04 | Ajustes pós-UAT (backend) | BE |
| S12-05 | Ajustes pós-UAT (frontend) | FE |
| S12-06 | Manual do usuário APS | DOC |
| S12-07 | Manual do usuário ESPECIALIZADO | DOC |
| S12-08 | Manual do GESTOR | DOC |
| S12-09 | Manual de administração (ADMIN) | DOC |
| S12-10 | Runbook operacional (incidentes, backups, restore) | DOC |
| S12-11 | Deploy de produção + smoke test | FS |
| S12-12 | Checkpoint final: handoff e encerramento | INFRA |

---

## 4. Estimativa de tempo até finalizar

O ritmo até aqui foi de **~1 sprint por sessão de trabalho assistida**. Porém S11
e S12 têm **dependências do mundo real** que não dependem só de escrever código.

### 4.1. Esforço de código (o que dá para adiantar aqui)
| Bloco | Esforço |
|---|---|
| S11 — LGPD, rate limiting, logs, axe-core, política de privacidade | **~2–3 dias** |
| **GEO-A** — modelo + CRUD + diretório + link no caso/reunião (só link) | **~1–2 dias** |
| **GEO-B** — haversine, proximidade, mapa Leaflet, relatório geo | **~2 dias** |
| S12 — manuais (6 docs), runbook, scripts de deploy/smoke | **~2–3 dias** |
| **Subtotal código** | **~7–9 dias de trabalho assistido** |

### 4.2. Dependências externas (calendário, não código)
Estas travam o encerramento e dependem de provisionamento/pessoas:
- **Ambiente de produção** (servidor/cloud, domínio, TLS) — precisa ser provisionado.
- **Conta Sentry** e credenciais de observabilidade.
- **Backups do Postgres** (bucket/rotina no ambiente real).
- **Credenciais Google Cloud** (verificação ao vivo do Calendar — já pendente).
- **UAT com usuários reais** (APS/ESP/GESTOR) — precisa de agenda de pessoas.

### 4.3. Prazo estimado até "pronto para produção"
| Cenário | Prazo |
|---|---|
| **Otimista** (infra e usuários disponíveis, foco total) | **~2–3 semanas** |
| **Realista** (provisionamento + agendar UAT + correções) | **~4–5 semanas** |
| **Conservador** (dependências externas lentas) | **~6–7 semanas** |

> **Resumo:** com o track Geo somado, o **código** restante é **~1,5–2 semanas**.
> O que ainda dita o prazo é **infra de produção + UAT com pessoas reais**.
> Estimativa central: **4 a 5 semanas** até o handoff final.
> (GEO-A cabe no MVP; GEO-B pode virar v2 pós-produção se as coordenadas não forem
> abastecidas a tempo, encurtando o caminho crítico.)

### 4.4. Caminho crítico sugerido
1. **S11 (código):** LGPD, rate limiting, logs, axe-core, política de privacidade.
2. **GEO-A (código):** diretório de unidades + link no caso/reunião — entra antes do UAT.
3. **Provisionar produção** (S12-01/02) — pode rodar em paralelo com 1 e 2.
4. **Deploy em staging → UAT** (S12-03) com usuários reais (produto já com Geo-A).
5. **Ajustes pós-UAT** (S12-04/05) + **manuais** (S12-06→10, em paralelo).
6. **GEO-B** (mapa/proximidade) — se houver coordenadas; senão vira v2.
7. **Deploy de produção + smoke test** (S12-11) e **handoff** (S12-12).

---

## 5. Riscos / pendências conhecidas
- **CI do org indisponível** (minutos de Actions esgotados) — merges vêm sendo
  feitos com **verificação local**. Resolver antes do deploy contínuo (S12-02).
- **Docker Desktop instável** na máquina de dev — atrapalha rodar Postgres/testes.
- **Google Calendar** aguarda credenciais reais para verificação ao vivo.
