# Checkpoint de Integração — Sprint 11 (LGPD, Segurança e Observabilidade)

**Objetivo:** endurecer o produto para um piloto real — proteção de dados
(LGPD), segurança de acesso e visibilidade operacional — deixando-o **pronto
para UAT**.

**Status:** ✅ Aprovado (código e documentação). Itens de infraestrutura têm
scripts/testes prontos; a ativação depende do ambiente de produção (S12).

---

## O que a Sprint 11 entregou

**Segurança (backend)**
- **Hardening (S11-01):** cabeçalhos de segurança sempre ativos
  (`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`,
  `Referrer-Policy`) e, fora de DEBUG, HTTPS/HSTS + cookies `Secure`.
- **Rate limiting (S11-03):** throttling global (anon/user) + escopo `login`
  dedicado contra força-bruta de credenciais.

**LGPD**
- **Retenção/anonimização (S11-02):** `Caso.anonimizar()` remove prontuário,
  descrição e parecer preservando metadados; comando `anonimizar_casos`
  (`--dias`, `--dry-run`) para execução periódica.
- **Inventário de dados** e **modelos de Política de Privacidade e Termos de
  Uso** (S11-01/08) em `docs/lgpd/` e `docs/politicas/`.

**Observabilidade**
- **Logs estruturados** no console + **Sentry opcional** (S11-05), inicializado
  só com `SENTRY_DSN` (sem PII), degradando graciosamente.

**Infraestrutura**
- **Backups (S11-04):** `scripts/backup_postgres.sh` (dump comprimido,
  timestamp, retenção) pronto para cron, com nota de restore.
- **Teste de carga (S11-06):** `loadtest/locustfile.py` cobrindo login, casos,
  notificações, unidades e relatórios.

**Acessibilidade (frontend)**
- **Auditoria axe-core (S11-07):** `e2e/a11y.spec.js` varre login e dashboard
  (WCAG A/AA) e falha em violações serious/critical — **sem violações graves**.

---

## Verificação
- **Back:** 191 testes (7 novos — throttle, headers, anonimização, comando);
  black + flake8 limpos.
- **Front:** `npm run lint` e `npm run build` limpos; **E2E 8/8** (inclui a11y).
- (CI do org segue indisponível; merges com verificação local, conforme combinado.)

## Definition of Done
- [x] Auditoria/adequação LGPD documentada
- [x] Retenção e anonimização de casos antigos
- [x] Rate limiting nos endpoints sensíveis
- [x] Backups automáticos do Postgres (script)
- [x] Observabilidade: logs estruturados + Sentry
- [x] Testes de carga (Locust)
- [x] Auditoria de acessibilidade (axe-core)
- [x] Política de Privacidade e Termos de Uso

## Pendências / próximos passos (S12)
- **Provisionar produção** e ativar de fato: HTTPS/HSTS, cron de backup,
  `SENTRY_DSN`, rodar o teste de carga contra o ambiente real.
- **Publicar** as versões oficiais de Política de Privacidade e Termos.
- Designar **Encarregado (DPO)** — campo de contato nos documentos.
- Seguir para **UAT** com usuários reais.
