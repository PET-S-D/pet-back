# Inventário de Dados Pessoais e Medidas LGPD (S11-01)

Documento de referência para a adequação do **Matrici@mente** à Lei nº
13.709/2018 (LGPD). Descreve quais dados pessoais o sistema trata, com qual
finalidade e as medidas técnicas adotadas.

> **Contexto:** o sistema apoia o **matriciamento** (discussão de casos entre
> a Atenção Primária e serviços especializados). Não armazena prontuário
> clínico completo — apenas um **identificador de prontuário** e a descrição
> textual do caso escrita pelo profissional.

## 1. Categorias de titulares e dados

| Titular | Dados tratados | Base legal (LGPD) |
|---|---|---|
| **Profissionais** (usuários) | nome, e-mail, perfil, unidade de vínculo | execução de contrato / legítimo interesse (art. 7, V/IX) |
| **Pacientes** (indireto) | identificador de prontuário, descrição do caso | tutela da saúde (art. 11, II, "f") |

Dado sensível: informação de saúde presente na **descrição do caso**
(art. 11). Tratada apenas por profissionais autorizados e vinculados ao caso.

## 2. Finalidade
- Encaminhar e discutir casos entre APS e serviço especializado.
- Agendar reuniões de matriciamento.
- Gerar indicadores gerenciais **agregados** (sem exposição individual a
  quem não participa do caso).

## 3. Medidas técnicas adotadas
- **Controle de acesso por perfil** (APS, Especializado, Gestor, Admin) e por
  participação no caso — relatórios só para Gestor/Admin.
- **Autenticação JWT** + **rate limiting** no login (S11-03) contra
  força-bruta.
- **Trilha de auditoria** (`CasoHistorico`): registra autor, data e motivo de
  cada transição de estado.
- **Retenção e anonimização** (S11-02): casos encerrados são anonimizados após
  o prazo `RETENCAO_CASOS_DIAS` (padrão 5 anos) — prontuário, descrição e
  parecer são removidos, preservando apenas metadados para estatística.
  Comando: `python manage.py anonimizar_casos`.
- **Transporte seguro**: em produção, HTTPS/HSTS e cookies `Secure` (S11-01).
- **Cabeçalhos de segurança**: `X-Content-Type-Options`, `X-Frame-Options:
  DENY`, `Referrer-Policy`.
- **Backups** cifrados/rotacionados do banco (S11-04) e monitoramento de erros
  via Sentry sem PII (`send_default_pii=False`, S11-05).

## 4. Direitos dos titulares
- **Acesso/portabilidade e correção** dos dados de profissionais: via módulo de
  administração (Admin) ou solicitação ao controlador.
- **Eliminação/anonimização**: aplicada automaticamente pela política de
  retenção; solicitações pontuais podem usar o `Caso.anonimizar()`.

## 5. Responsabilidades
- **Controlador:** a instituição de saúde que opera o sistema.
- **Encarregado (DPO):** a ser designado pela instituição.
- **Operador:** equipe técnica que mantém a infraestrutura.

> Este inventário deve ser revisado a cada mudança relevante de tratamento de
> dados (novos campos, integrações ou finalidades).
