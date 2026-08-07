# ADR-002 — Estratégia de autenticação (JWT)

**Status:** Aceito
**Data:** 2026-07 (Sprint 1)

## Contexto

A API precisa autenticar profissionais e autorizar cada ação conforme o perfil
(APS, ESPECIALIZADO, GESTOR, ADMIN). O frontend é uma SPA (React) separada do
backend (DRF), servida de outra origem em dev. Requisitos:

- login por e-mail + senha;
- o front guarda a sessão e a reenvia a cada requisição;
- o back valida a identidade sem manter estado de sessão em servidor (escala e
  simplicidade);
- expiração curta do acesso, com renovação sem novo login frequente.

## Decisão

Autenticação **stateless por JWT** com **djangorestframework-simplejwt**.

- **Login:** `POST /api/auth/login/` recebe `email` + `password` e devolve dois
  tokens: **access** (curto, 60 min) e **refresh** (7 dias).
- **Uso:** o front envia `Authorization: Bearer <access>` em cada requisição; o
  back valida a assinatura (sem consultar sessão no banco).
- **Renovação:** `POST /api/auth/refresh/` troca um refresh válido por um novo
  access. Um interceptor no front renova automaticamente ao receber 401 e
  refaz a requisição, transparente para o usuário.
- **Identidade:** `GET /api/auth/me/` devolve o usuário logado (nome, e-mail,
  perfil, unidade) para o front montar o contexto de autenticação.
- **Autorização:** feita por perfil via permissões do DRF (ex.: `IsAPS`,
  `IsAdminPerfil`) e por escopo nos querysets (cada um só enxerga os casos que
  lhe competem). O identificador de login é o **e-mail** (`USERNAME_FIELD`).
- **Armazenamento no front:** tokens no `localStorage`. Aceitável para o piloto;
  o endurecimento (cookies httpOnly / rotação de refresh) fica registrado como
  melhoria de segurança para produção.

## Alternativas consideradas

- **Sessão do Django (cookies):** simples, mas acopla SPA e API à mesma origem e
  exige tratamento de CSRF no fluxo cross-origin. Menos natural para SPA + API.
- **OAuth2 / provedor externo (ex.: Google):** overkill para o login interno da
  fase atual; integração com Google fica prevista para agendamento (Sprint 7).

## Consequências

- Back sem estado de sessão → simples de escalar e testar.
- Renovação transparente melhora a experiência sem sacrificar a expiração curta.
- Débito de segurança conhecido: tokens em `localStorage`. Endurecer antes de
  produção (ver backlog de LGPD/segurança, Sprint 11).
