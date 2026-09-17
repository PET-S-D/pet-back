# Checkpoint de Integração — Sprint GEO-B (Mapa e Inteligência Espacial)

**Objetivo:** transformar as coordenadas das unidades (opcionais em GEO-A) em
valor de uso — mapa da rede, sugestão de encaminhamento por proximidade e
leitura geográfica da demanda para a gestão. Mapa via **Leaflet + OpenStreetMap**
(grátis, sem chave de API).

**Status:** ✅ Aprovado (código). Uso pleno depende de latitude/longitude
cadastradas nas unidades — sem coordenadas, cada recurso degrada com aviso.

---

## O que a GEO-B entregou

**Backend**
- **Distância Haversine (GEO-B1):** util puro, sem dependências.
- **Unidades mais próximas (GEO-B2):** `GET /api/auth/unidades/proximas/` —
  ordena unidades ativas com coordenadas por distância de uma origem
  (`?origem=<id>` ou `?lat=&lon=`), com `?tipo=`, exclusão de APS e `?limite=`.
  Retorna `distancia_km`.
- **Relatório geográfico (GEO-B5):** `GET /api/relatorios/geografico/` — casos
  por município e por unidade de destino com coordenadas (para o mapa).
  Cacheado por versão como os demais relatórios.
- **Filtro por município (GEO-B6):** `?municipio=` nos relatórios.
- **PDF do diretório (GEO-B7):** `GET /api/auth/unidades/export-pdf/`
  (reportlab, identidade visual, respeita filtros).

**Frontend**
- **Componente `MapaUnidades`** (Leaflet/OSM, `CircleMarker` — sem assets de
  ícone, raio por volume de casos), reutilizado no Diretório e nos Relatórios.
- **Diretório:** alternador **"Ver no mapa"** (GEO-B4) e **"Exportar PDF"** (B7).
- **Novo caso:** chips com as **unidades mais próximas** do profissional,
  clicáveis para preencher o destino (GEO-B3).
- **Relatórios:** seção de **distribuição geográfica** (mapa com bolhas por
  unidade + tabela por município) e **filtro por município** (B5/B6).

---

## Verificação
- **Back:** 184 testes (12 novos de GEO-B — haversine, proximas, geográfico,
  PDF); black + flake8 limpos.
- **Front:** `npm run lint` e `npm run build` limpos (Leaflet no bundle,
  PWA gerado); E2E Playwright **6/6**.
- (CI do org segue indisponível; merges com verificação local, conforme combinado.)

## Definition of Done
- [x] Cálculo de distância (Haversine)
- [x] Endpoint de unidades mais próximas
- [x] Sugestão de encaminhamento por proximidade
- [x] Mapa da rede (Leaflet + OSM)
- [x] Relatório geográfico (por município + mapa)
- [x] Filtro por município nos relatórios
- [x] Export PDF do diretório
- [x] Testes back (12) + suíte verde + E2E 6/6

## Pendências / próximos passos
- **Cadastrar latitude/longitude** das unidades reais para habilitar mapa,
  proximidade e o mapa da demanda (hoje só o link do Maps está garantido).
- Track Geo concluído (A + B). Próximo natural: **Sprint 11 (LGPD/segurança)**
  e depois **Sprint 12 (produção/UAT/handoff)**.
