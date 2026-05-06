# **Glossário de Domínio — Matrici@mente**

**Status:** Aprovado  
 **Versão:** 1.0 — Sprint 0  
 **Baseado em:** Documento de Requisitos v1.2, Seção 8

Este glossário centraliza os termos do domínio de saúde mental e matriciamento utilizados no projeto. Todos os membros do time — desenvolvedores, designers e gestores — devem consultá-lo ao nomear modelos, endpoints, variáveis e componentes de interface, garantindo que o código reflita a linguagem do negócio.

---

## **Índice**

* [Conceitos de Saúde e Serviços](https://claude.ai/chat/338f6e85-a614-400a-9bc1-e46ce92c05a2#conceitos-de-sa%C3%BAde-e-servi%C3%A7os)  
* [Equipes e Profissionais](https://claude.ai/chat/338f6e85-a614-400a-9bc1-e46ce92c05a2#equipes-e-profissionais)  
* [Fluxo de Matriciamento](https://claude.ai/chat/338f6e85-a614-400a-9bc1-e46ce92c05a2#fluxo-de-matriciamento)  
* [Perfis da Plataforma](https://claude.ai/chat/338f6e85-a614-400a-9bc1-e46ce92c05a2#perfis-da-plataforma)  
* [Termos Técnicos e Legais](https://claude.ai/chat/338f6e85-a614-400a-9bc1-e46ce92c05a2#termos-t%C3%A9cnicos-e-legais)  
* [Termos da Plataforma](https://claude.ai/chat/338f6e85-a614-400a-9bc1-e46ce92c05a2#termos-da-plataforma)

---

## **Conceitos de Saúde e Serviços**

### **APS — Atenção Primária à Saúde**

Primeiro nível de contato da população com o sistema de saúde. Responsável pelo cuidado longitudinal, contínuo e integral do paciente. Engloba UBS, ESF, CnaR e EMULTI vinculada à atenção básica.  
 **No sistema:** representa a origem de uma solicitação de matriciamento. O modelo `Unidade` usa o tipo `APS`.

### **UBS — Unidade Básica de Saúde**

Estrutura física onde operam as equipes de atenção primária (ESF, EMULTI, etc.). É a unidade de referência territorial para a população adscrita.

### **ESF — Estratégia Saúde da Família**

Principal modalidade de organização da atenção básica no Brasil. Equipes compostas por médico, enfermeiro, técnico de enfermagem e agentes comunitários de saúde. Podem solicitar matriciamento.

### **CAPS — Centro de Atenção Psicossocial**

Serviço especializado em saúde mental, substitutivo ao modelo manicomial. Atende pessoas com transtornos mentais graves e persistentes. É um dos principais serviços da **Equipe Matriciadora**.  
 **Tipos:** CAPS I, CAPS II, CAPS III, CAPSi (infância), CAPSad (álcool e drogas).  
 **No sistema:** modelo `Unidade` com tipo `CAPS`.

### **CnaR — Consultório na Rua**

Equipe de saúde especializada no atendimento de pessoas em situação de rua, de forma itinerante. Composta por equipe multiprofissional de nível superior. Pode solicitar matriciamento.

### **EMULTI — Equipe Multiprofissional**

Equipe de composição variada (psicólogo, assistente social, fisioterapeuta, nutricionista, etc.) que estÁ vinculada à APS  
 **Atenção:** o mesmo profissional de uma EMULTI pode atuar como solicitante **ou** como matriciador, conforme seu vínculo — ver Seção 3 dos Requisitos e ponto aberto nº 4\.

### **Ambulatório**

Serviço de saúde que oferece consultas e procedimentos sem internação. No contexto do Matrici@mente, os ambulatórios vinculados a universidades (com psiquiatra e psicólogo) podem atuar **nos dois lados** do fluxo: como solicitante de APS ou como equipe matriciadora.  
 **No sistema:** modelo `Unidade` com tipo `AMB`.

### **Atenção Especializada em Saúde Mental**

Nível de cuidado que oferece suporte técnico às equipes de atenção primária. Inclui CAPS, ambulatórios e serviços correlatos. No sistema, corresponde aos usuários com perfil `ESPECIALIZADO`.

---

## **Equipes e Profissionais**

### **Equipe de Referência**

Equipe da APS responsável pelo cuidado longitudinal do paciente. É ela quem **abre** a solicitação de matriciamento na plataforma. Profissionais habilitados por serviço:

| Serviço | Profissionais |
| ----- | ----- |
| ESF e AB | Enfermeiro, Médico, Assistente Social |
| CnaR | Equipe multiprofissional de nível superior |
| EMULTI (APS) | Equipe multiprofissional |
| Ambulatório | Psiquiatra, Psicólogo |

### **Equipe Matriciadora**

Equipe da Atenção Especializada que apoia a Equipe de Referência **sem assumir o cuidado direto** do paciente. É ela quem **recebe e conduz** o matriciamento. Profissionais habilitados por serviço:

| Serviço | Profissionais |
| ----- | ----- |
| EMULTI e CAPS | Equipe multiprofissional de nível superior |
| Ambulatório vinculado à Universidade | Psiquiatra, Psicólogo |

### **Apoio Matricial**

Metodologia de trabalho em que a Equipe Matriciadora oferece suporte técnico-pedagógico à Equipe de Referência, sem que o paciente precise ser transferido. O matriciamento é a **operacionalização** deste apoio.

---

## **Fluxo de Matriciamento**

### **Matriciamento**

Modalidade de suporte técnico-pedagógico entre equipes de saúde, visando qualificar a atenção e **evitar encaminhamentos desnecessários**. É o processo central que a plataforma apoia e registra.

### **Caso de Matriciamento**

Solicitação formal de apoio entre equipes, vinculada a um paciente específico. É a entidade central do sistema — modelo `Caso` no backend.  
 **Ciclo de vida (estados):**

ABERTO → EM\_DISCUSSAO → AGUARDANDO\_REUNIAO → ENCERRADO  
                     ↘ AGUARDANDO\_COMPLEMENTO ↗  
                     ↘ RECUSADO

| Estado | Descrição |
| ----- | ----- |
| `ABERTO` | Caso criado pela APS, aguardando análise do especializado |
| `EM_DISCUSSAO` | Especializado aceitou; discussão em andamento |
| `AGUARDANDO_COMPLEMENTO` | Especializado solicitou mais informações à APS |
| `AGUARDANDO_REUNIAO` | Reunião de matriciamento agendada |
| `ENCERRADO` | Caso concluído com parecer final registrado |
| `RECUSADO` | Especializado recusou com justificativa obrigatória |

### **Parecer Final**

Registro clínico-técnico produzido pela Equipe Matriciadora ao encerrar um caso, contendo as condutas definidas após a discussão e/ou reunião. Campo obrigatório no encerramento.  
 **Atenção LGPD:** o parecer é interno à plataforma; o **Relatório de Processo** exportado em PDF **não inclui** o conteúdo clínico do parecer.

### **Reunião de Matriciamento**

Encontro formal entre Equipe de Referência e Equipe Matriciadora para discussão de caso(s). Pode ser presencial ou remota. Ao agendar, o caso passa para `AGUARDANDO_REUNIAO`.

### **Contrarreferência**

Retorno formal de informações do serviço especializado para a APS após o atendimento. No sistema, pode originar a abertura de um caso pelo lado especializado (fluxo inverso).

### **Encaminhamento**

Transferência do cuidado do paciente de um serviço para outro. O matriciamento **visa evitar** encaminhamentos desnecessários — a discussão de caso substitui o encaminhamento quando possível.

---

## **Perfis da Plataforma**

### **Profissional APS (`perfil: APS`)**

Usuário vinculado a uma unidade de atenção primária. Pode abrir casos, participar de discussões, responder complementos, confirmar reuniões e avaliar o processo após o encerramento.

### **Profissional Especializado (`perfil: ESPECIALIZADO`)**

Usuário vinculado a um serviço de atenção especializada. Pode aceitar/recusar casos, conduzir discussões, solicitar complementos, propor reuniões e encerrar casos com parecer final.

### **Gestor / Supervisor (`perfil: GESTOR`)**

Coordenador de saúde ou gerente de unidade. Acessa apenas indicadores quantitativos e relatórios gerenciais. **Não tem acesso** ao conteúdo das discussões nem a dados de identificação de pacientes.

### **Administrador do Sistema (`perfil: ADMIN`)**

Responsável pela operação técnica da plataforma. Cadastra e inativa profissionais, gerencia unidades e permissões. Não participa do fluxo clínico.

---

## **Termos Técnicos e Legais**

### **LGPD — Lei Geral de Proteção de Dados**

Lei nº 13.709/2018 que regula o tratamento de dados pessoais no Brasil. O sistema lida com dados sensíveis de saúde (categoria especial na LGPD), exigindo: base legal explícita, minimização de dados, política de retenção, direito de portabilidade e anonimização após o prazo de retenção.  
 **No backlog:** tasks marcadas com label `LGPD` têm impacto direto na conformidade.

### **CFM — Conselho Federal de Medicina**

Órgão regulador da prática médica no Brasil. Emite resoluções sobre prontuário eletrônico e registros em saúde digital que impactam os requisitos do sistema (RNF07).

### **CFP — Conselho Federal de Psicologia**

Órgão regulador da psicologia. Assim como o CFM, possui diretrizes para registros em saúde digital.

### **Prontuário**

Documento único constituído de um conjunto de informações, sinais e imagens registradas, geradas a partir de fatos, acontecimentos e situações sobre a saúde do paciente. **No sistema:** o número de prontuário é o identificador do paciente no cadastro do caso (ponto aberto nº 7 nos requisitos — a definir com o cliente).

### **Dado de Identificação do Paciente**

Qualquer informação que permita identificar diretamente um paciente (nome, CPF, data de nascimento, etc.). **Os relatórios exportados pela plataforma não contêm dados de identificação** — usam apenas o número/identificador do caso (definição revisada na v1.1 dos requisitos).

---

## **Termos da Plataforma**

### **Relatório de Processo de Matriciamento**

Documento gerado pela plataforma contendo exclusivamente dados organizacionais da reunião: identificador do caso, profissionais e instituições participantes, datas, horários, duração e histórico de status. **Não contém** dados clínicos nem identificação do paciente.  
 Exportável em PDF (RF21) — modelo `Caso` \+ `CasoHistorico` \+ `Reuniao`.

### **Relatório Gerencial**

Relatório de indicadores quantitativos acessível ao perfil GESTOR. Contém: volume de casos por estado, tempo médio de resposta, profissionais mais ativos, reuniões agendadas vs. realizadas. Exportável em CSV e Excel (RF24).

### **Notificação**

Alerta in-app gerado automaticamente por eventos do sistema (novo caso, aceite, recusa, comentário, agendamento, lembrete). Modelo `Notificacao` com destinatário, tipo, payload e flag `lida`.

### **CasoHistorico**

Registro imutável de cada mudança de estado de um caso, com autor e timestamp. Gerado automaticamente via Django signals. É a trilha de auditoria do ciclo de vida do caso (RF09, RNF06).

---

## **Convenções de nomenclatura no código**

Para garantir consistência entre o domínio e o código:

| Termo do domínio | Nome no backend (Python/Django) | Nome no frontend (React) |
| ----- | ----- | ----- |
| Caso de Matriciamento | `Caso` | `Case` / `caso` |
| Histórico do caso | `CasoHistorico` | `CaseHistory` |
| Unidade de saúde | `Unidade` | `Unit` / `unidade` |
| Profissional APS | `perfil = 'APS'` | `role: 'APS'` |
| Profissional Especializado | `perfil = 'ESPECIALIZADO'` | `role: 'ESPECIALIZADO'` |
| Parecer final | `parecer_final` | `finalOpinion` |
| Reunião de matriciamento | `Reuniao` | `Meeting` / `reuniao` |
| Notificação | `Notificacao` | `Notification` |

---

## **Histórico de revisões**

| Versão | Data | Autor | Descrição |
| ----- | ----- | ----- | ----- |
| 1.0 | 06/05/26 | Time de desenvolvimento | Versão inicial baseada nos Requisitos |
| 1.0 | 06/05/26 | *Bruna Kívia e Yanna Cristina* | Revisão clínica aprovada  |

---

