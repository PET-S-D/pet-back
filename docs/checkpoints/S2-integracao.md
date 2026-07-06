# Checkpoint de Integração — Sprint 2 (S2-09)

**Objetivo:** validar o fluxo "criar e listar casos" ponta-a-ponta e revisar o
contrato OpenAPI atualizado com os endpoints de casos.

**Status:** ✅ Aprovado.

---

## Demo — APS cria, ESPECIALIZADO vê na lista

Fluxo percorrido em ambiente de dev (backend real + front):

| # | Ator | Ação | Resultado |
|---|------|------|-----------|
| 1 | APS (Marina, UBS Vila Nova) | Login → dashboard | ✅ vê "+ Novo caso" (botão só para APS) |
| 2 | APS | Cria caso `PRT-2024-001` destinado ao CAPS III Boa Vista | ✅ `POST /api/casos/` 201, estado ABERTO |
| 3 | APS | Abre o detalhe do caso | ✅ dados, badge de estado e timeline de histórico |
| 4 | ESPECIALIZADO (Rafael, CAPS III Boa Vista) | Login → dashboard | ✅ vê o caso na lista (destinado à sua unidade); **sem** botão "+ Novo caso" |

Escopo por perfil confirmado: o especialista enxerga o caso destinado à sua
unidade, criado por outro profissional (APS), sem conseguir criar casos.

---

## Contrato OpenAPI

O schema OpenAPI 3 passou a ser gerado por **drf-spectacular**:

- `GET /api/schema/` — documento OpenAPI 3 (JSON)
- `GET /api/docs/` — Swagger UI
- Arquivo versionado: [`openapi.json`](../../openapi.json) (regenerar com
  `python manage.py spectacular --format openapi-json --file openapi.json`)

Endpoints publicados no contrato:

```
/api/auth/login/            POST
/api/auth/refresh/          POST
/api/auth/me/               GET
/api/auth/users/            GET  POST
/api/auth/users/{id}/       GET  PUT PATCH DELETE
/api/auth/unidades/         GET
/api/auth/unidades/{id}/    GET
/api/casos/                 GET  POST      (S2-03 / S2-02)
/api/casos/{id}/            GET            (S2-07, com timeline de histórico)
```

Revisão: o contrato reflete os endpoints de casos entregues na Sprint 2
(criação restrita a APS, listagem com escopo/filtros, detalhe com histórico).

---

## Cobertura automatizada

- App `casos`: 34 testes (modelo, criação, listagem/escopo, retrieve, auditoria)
- Suíte total do backend: 52 testes — verdes no CI
- E2E de login (front): verde no CI

---

## Bugs

Nenhum bug em aberto ao fechar o checkpoint. Correções de campo/permite feitas
nas próprias tasks da sprint (ver histórico de PRs).

## Definition of Done

- [x] Demo: APS cria caso, ESPECIALIZADO vê na lista
- [x] Revisão de contrato OpenAPI atualizado
- [x] Testes passando no CI
