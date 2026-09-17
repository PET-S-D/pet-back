# Checkpoint de Integração — Sprint GEO-A (Diretório de Unidades)

**Objetivo:** dar à rede uma dimensão geográfica utilizável já no beta —
cada unidade de saúde com endereço e link de localização no mapa, abastecidos
manualmente pela gestão. Nesta fase usamos **apenas o link do Maps**;
latitude/longitude ficam opcionais para habilitar mapa e proximidade em GEO-B.

**Status:** ✅ Aprovado.

---

## O que a GEO-A entregou

**Backend**
- **Modelo `Unidade` estendido (GEO-A1):** `endereco`, `uf`, `cep`, `maps_url`,
  `latitude`/`longitude` (opcionais), `telefone`, `horario`, `ativa`.
  Migração `accounts/0004`.
- **CRUD de unidades (GEO-A2):** `UnidadeViewSet` passou de somente-leitura para
  CRUD completo. Leitura liberada a qualquer autenticado (alimenta seletores do
  app e o Diretório); **escrita restrita a ADMIN/GESTOR** via
  `IsAdminOuGestorOuLeitura`.
- **Validação de `maps_url`:** aceita apenas provedores conhecidos
  (Google Maps, OpenStreetMap, Waze) — evita colar link arbitrário.
- **Filtros (GEO-A3):** `?tipo`, `?municipio`, `?ativa`, `?search`
  (nome/município/endereço).
- **Admin** com fieldsets de localização.

**Frontend**
- **Diretório de Unidades (GEO-A4):** rota `/unidades`, filtros (busca, tipo,
  mostrar inativas), cartões com endereço, contato e botão **"Abrir no Maps"**.
  ADMIN/GESTOR criam/editam via modal (sem sair do app).
- **Card da unidade destino no caso (GEO-A5):** mostra endereço + link do Maps.
- **Local da reunião (GEO-A6):** link do Maps da unidade destino no item da
  reunião.
- Link **"Unidades"** na barra lateral (visível a todos os autenticados).

---

## Verificação
- **Back:** 172 testes (10 novos de GEO-A — filtros, escrita restrita, validação
  de `maps_url`); black + flake8 limpos.
- **Front:** `npm run lint` e `npm run build` limpos; E2E Playwright **6/6**
  (novo teste de navegação ao Diretório conferindo o link do Maps).
- (CI do org segue indisponível; merges com verificação local, conforme combinado.)

## Definition of Done
- [x] Campos de localização no modelo de unidade
- [x] CRUD restrito a ADMIN/GESTOR + leitura aberta
- [x] Validação do link do Maps
- [x] Filtros no endpoint de unidades
- [x] Página de Diretório de Unidades com "Abrir no Maps"
- [x] Link do Maps no caso e na reunião
- [x] Testes back (10) + E2E (1) + suíte verde

## Pendências / próximos passos
- **Abastecer os dados** das unidades reais (endereço + link) — tarefa da gestão.
- **GEO-B** (mapa Leaflet + proximidade) depende de `latitude`/`longitude`
  preenchidos; enquanto só houver link, GEO-B pode ser adiada para v2.
