# ADR 0001 — Estrategia de notificacoes em tempo real

## Titulo

Adotar polling periodico para notificacoes no MVP e adiar Django Channels/WebSocket para pos-MVP.

## Status

Aceito

## Contexto

A Sprint 4 entrega o subsistema de notificacoes do Matrici@mente:

- **S4-01/S4-02** — modelo `Notificacao` e geracao automatica por eventos de
  caso (caso criado, transicao de estado, novo comentario) via signals.
- **S4-04** — sino de notificacoes no frontend, que hoje consulta a API
  `GET /api/notificacoes/` periodicamente (**polling a cada 30s**) para atualizar
  a contagem de nao lidas.

O card **S4-03** propunha um spike de **Django Channels** para entregar as
notificacoes por **WebSocket** (push em tempo real), tendo como criterio de
aceite original "POC funcional com WebSocket".

Ao avaliar o custo/beneficio dentro do cronograma do MVP, ficou claro que um
canal WebSocket funcional em producao exige mudancas de infraestrutura
relevantes (camada ASGI, servidor de canais, broker) que nao se justificam
para o volume e os requisitos atuais. Este ADR registra a decisao tomada no
lugar da POC.

## Decisao

Para o MVP, **manter o polling periodico (a cada 30s)** ja implementado no sino
(S4-04) como mecanismo de entrega de notificacoes. **Adiar a adocao de Django
Channels/WebSocket para pos-MVP.**

Justificativa:

- **Simplicidade operacional** — o polling roda sobre o mesmo stack HTTP/WSGI
  ja em producao. Nao introduz agora nenhum componente novo (sem camada ASGI,
  sem servidor de canais, sem broker/daemon extra para manter, monitorar e
  implantar).
- **Volume esperado baixo** — o piloto atende poucas unidades e um numero
  reduzido de profissionais simultaneos. A carga gerada por uma consulta leve
  a cada 30s e perfeitamente absorvida pela API atual.
- **Custo/beneficio** — a diferenca de latencia entre "ate 30s" (polling) e
  "instantaneo" (WebSocket) nao e critica para o fluxo de matriciamento, que e
  assincrono por natureza (discussao de casos ao longo de horas/dias). O ganho
  de experiencia nao compensa, neste momento, o custo de infraestrutura e
  manutencao de um canal persistente.
- **Reaproveitamento** — a geracao de notificacoes (S4-02) ja centraliza a
  logica de destinatarios; migrar para push no futuro nao exige repensar as
  regras de negocio, apenas o transporte.

## Alternativas consideradas

1. **Polling periodico (ESCOLHIDA)** — cliente consulta a API a cada 30s.
   - Pros: zero infraestrutura nova, simples de testar e depurar, ja implementado.
   - Contras: latencia de ate 30s; trafego constante mesmo sem novidades.

2. **WebSocket com Django Channels** — push em tempo real.
   - Pros: latencia proxima de zero; base para futuros recursos interativos
     (ex.: chat em tempo real).
   - Contras: exige camada ASGI, servidor de canais (daemon), e um
     *channel layer* com Redis; aumenta a complexidade de deploy, observabilidade
     e testes. Sobredimensionado para o volume do MVP.

3. **Server-Sent Events (SSE)** — push unidirecional sobre HTTP.
   - Pros: mais simples que WebSocket, sem protocolo novo no cliente.
   - Contras: ainda requer conexoes de longa duracao e workers compativeis
     (ASGI/streaming); ganho marginal sobre o polling para o volume atual.

## Consequencias

**Positivas**

- Entrega do MVP sem novos componentes de infraestrutura para provisionar e manter.
- Caminho de teste e depuracao simples (requisicoes HTTP comuns).

**Negativas / limitacoes**

- Notificacoes tem latencia de ate 30s.
- Ha trafego de polling mesmo quando nao ha eventos novos (mitigado pelo
  intervalo de 30s e pela resposta leve da API).

**Gatilho para reavaliar (pos-MVP)**

Reabrir a decisao e retomar o spike de WebSocket quando ocorrer qualquer um dos
seguintes:

- Surgir a necessidade de **chat/discussao em tempo real** (previsto como
  candidato na **Sprint 5**), onde a latencia do polling degrada a experiencia.
- O volume de usuarios simultaneos crescer a ponto de o trafego de polling
  pesar sobre a API.
- Requisito explicito de notificacao instantanea (ex.: alertas criticos que
  nao toleram atraso de 30s).

**O que uma solucao WebSocket exigiria (referencia futura)**

- **Django Channels** — biblioteca de suporte a WebSocket/consumers no Django.
- **Camada ASGI** — trocar/complementar o WSGI por um servidor ASGI
  (ex.: Daphne ou Uvicorn) para lidar com conexoes de longa duracao.
- **Channel layer com Redis** — backend de mensageria para distribuir eventos
  entre processos/consumers (`channels_redis`), incluindo o Redis como novo
  componente de infraestrutura a provisionar e monitorar.
