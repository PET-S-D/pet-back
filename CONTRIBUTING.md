# Guia de Contribuição — Matrici@mente

Obrigado por contribuir com o Matrici@mente! Este documento descreve os padrões e o fluxo de trabalho adotados pelo time para garantir qualidade, rastreabilidade e colaboração eficiente.

> Este guia se aplica a ambos os repositórios: **pet-back** (Django) e **pet-front** (React/Vite).

---

## Índice

1. [Pré-requisitos](#pré-requisitos)
2. [Configuração do ambiente local](#configuração-do-ambiente-local)
3. [Fluxo de trabalho Git](#fluxo-de-trabalho-git)
4. [Conventional Commits](#conventional-commits)
5. [Padrões de código](#padrões-de-código)
6. [Testes](#testes)
7. [Pull Requests](#pull-requests)
8. [Revisão de código](#revisão-de-código)
9. [Reportando bugs e sugerindo melhorias](#reportando-bugs-e-sugerindo-melhorias)

---

## Pré-requisitos

Antes de começar, certifique-se de ter instalado:

- **Git** ≥ 2.40
- **Docker** e **Docker Compose** (para ambiente local completo)
- **Python** ≥ 3.11 e **pip** (para desenvolvimento backend isolado)
- **Node.js** ≥ 20 e **npm** ≥ 10 (para desenvolvimento frontend isolado)

---

## Configuração do ambiente local

### 1. Clone o repositório

```bash
# Backend
git clone https://github.com/PET-S-D/pet-back.git
cd pet-back

# Frontend
git clone https://github.com/PET-S-D/pet-front.git
cd pet-front
```

### 2. Suba o ambiente com Docker Compose

```bash
# Na raiz do projeto (onde está o docker-compose.yml)
cp .env.example .env        # preencha as variáveis necessárias
docker compose up --build
```

### 3. (Backend) Instale os hooks de pre-commit

```bash
pip install pre-commit
pre-commit install
```

A partir deste momento, `black` e `flake8` rodarão automaticamente antes de cada commit.

### 4. (Frontend) Instale as dependências

```bash
npm ci
```

---

## Fluxo de trabalho Git

O projeto adota o modelo **GitHub Flow** com duas branches protegidas:

```
main        ← produção / releases oficiais
develop     ← integração contínua (base para novas features)
```

### Passo a passo para contribuir

```
1. Atualize seu develop local
   git checkout develop
   git pull origin develop

2. Crie uma feature branch a partir de develop
   git checkout -b feat/nome-descritivo-da-tarefa

3. Desenvolva e faça commits seguindo o padrão Conventional Commits

4. Envie sua branch para o repositório remoto
   git push origin feat/nome-descritivo-da-tarefa

5. Abra um Pull Request de feat/... → develop

6. Aguarde pelo menos 1 aprovação de code review

7. Após aprovação: merge em develop (squash merge recomendado)

8. Releases periódicas: develop → main (via PR com tag de versão)
```

### Regras de nomenclatura de branches

| Prefixo | Quando usar | Exemplo |
|---|---|---|
| `feat/` | Nova funcionalidade | `feat/s1-02-endpoints-jwt` |
| `fix/` | Correção de bug | `fix/s3-01-transicao-403` |
| `chore/` | Tarefas de infra/config | `chore/s0-02-pipeline-ci-backend` |
| `docs/` | Documentação | `docs/s0-08-adr-001-stack` |
| `test/` | Somente testes | `test/s2-08-modelo-caso` |
| `hotfix/` | Correção urgente em main | `hotfix/login-crash-producao` |

> **Dica:** Inclua o ID da task do backlog no nome da branch para rastreabilidade (ex.: `feat/s1-05-tela-login`).

---

## Conventional Commits

Todos os commits **devem** seguir a especificação [Conventional Commits v1.0](https://www.conventionalcommits.org/pt-br/v1.0.0/).

### Formato

```
<tipo>(<escopo>): <descrição curta>

[corpo opcional]

[rodapé opcional]
```

### Tabela de prefixos

| Tipo | Quando usar | Gera versão? |
|---|---|---|
| `feat` | Nova funcionalidade para o usuário | ✅ MINOR |
| `fix` | Correção de bug para o usuário | ✅ PATCH |
| `docs` | Apenas mudanças em documentação | ❌ |
| `style` | Formatação, ponto-e-vírgula, etc. (sem mudança de lógica) | ❌ |
| `refactor` | Refatoração de código (sem feat nem fix) | ❌ |
| `test` | Adição ou correção de testes | ❌ |
| `chore` | Tarefas de build, CI, dependências | ❌ |
| `perf` | Melhoria de performance | ✅ PATCH |
| `ci` | Mudanças nos arquivos de CI/CD | ❌ |
| `revert` | Reversão de commit anterior | ✅ PATCH |

### Escopos recomendados

Use o módulo do sistema como escopo:

`auth` · `casos` · `comunicacao` · `agendamento` · `relatorios` · `infra` · `design`

### Exemplos de commits válidos

```bash
# Feature simples
feat(auth): adiciona endpoint POST /api/auth/login com JWT

# Fix com referência ao issue
fix(casos): corrige validação de unidade_destino no POST /api/casos
Closes #47

# Breaking change
feat(auth)!: altera payload do token JWT para incluir perfil

BREAKING CHANGE: o campo 'role' foi renomeado para 'perfil' no access token.
Clientes que consomem o token diretamente precisam ser atualizados.

# Chore de infra
chore(infra): adiciona serviço Redis ao docker-compose

# Docs
docs(adr): adiciona ADR-002 sobre estratégia de autenticação JWT

# Test
test(casos): adiciona testes unitários para transições de estado inválidas

# Commit de CI
ci: adiciona cache de dependências npm no workflow frontend
```

### Commits inválidos (não serão aceitos no CI)

```bash
# ❌ Sem tipo
"ajustei a tela de login"

# ❌ Tipo inválido
"update: corrige bug no login"

# ❌ Descrição em maiúsculo
"feat(auth): Adiciona endpoint de login"

# ❌ Ponto final na descrição
"feat(auth): adiciona endpoint de login."
```

---

## Padrões de código

### Backend (Python / Django)

- **Formatação:** [`black`](https://black.readthedocs.io/) — executado automaticamente pelo pre-commit
- **Linting:** [`flake8`](https://flake8.pycqa.org/) — line-length configurado para 88 (compatível com black)
- **Imports:** [`isort`](https://pycqa.github.io/isort/) — organização automática de imports
- **Type hints:** recomendado em funções públicas

```python
# ✅ Correto
def criar_caso(request: Request, serializer: CasoSerializer) -> Response:
    ...

# ❌ Evitar
def criar_caso(request, serializer):
    ...
```

### Frontend (TypeScript / React)

- **Linting:** [`ESLint`](https://eslint.org/) com flat config (v9)
- **Formatação:** [`Prettier`](https://prettier.io/)
- **Scripts disponíveis:**

```bash
npm run lint      # verifica o código
npm run format    # formata com Prettier
npm run build     # verifica se o bundle compila
npm run storybook # abre o Storybook dos componentes
```

- Componentes devem usar os **tokens do Design System** (`docs/design-system.md`)
- Prefira **componentes funcionais** com hooks a class components

---

## Testes

### Backend

```bash
# Rodar todos os testes
docker compose exec backend python manage.py test

# Com cobertura
docker compose exec backend coverage run manage.py test
docker compose exec backend coverage report
```

- Cobertura mínima exigida: **80%** por app
- Testes devem cobrir: cenários de sucesso, cenários de erro e validações de permissão

### Frontend

```bash
# Testes unitários
npm run test

# Testes E2E (Cypress / Playwright)
npm run test:e2e
```

- Novos componentes devem ter **story no Storybook**
- Fluxos críticos devem ter cobertura E2E

> **Regra geral:** nenhum PR que introduza nova funcionalidade deve ser mergeado sem testes correspondentes.

---

## Pull Requests

### Antes de abrir um PR

- [ ] Branch atualizada com `develop` (`git rebase develop` ou `git merge develop`)
- [ ] Todos os testes passando localmente
- [ ] Pre-commit hooks executados sem erros (backend)
- [ ] `npm run lint` e `npm run build` sem erros (frontend)
- [ ] Sem arquivos desnecessários (`.env`, `__pycache__`, `node_modules`, etc.)

### Preenchendo o template de PR

Use o template disponível em `.github/pull_request_template.md`. Campos obrigatórios:

- **Task relacionada:** link para a issue no GitHub (ex.: `Closes #23`)
- **O que foi feito:** descrição objetiva das mudanças
- **Como testar:** passo a passo para o revisor validar
- **Tipo de mudança:** feature / bugfix / refactor / docs / chore

### Regras de merge

| Branch destino | Branch origem | Aprovações necessárias |
|---|---|---|
| `main` | `develop` | ≥ 1 review + CI verde |
| `develop` | `feat/*`, `fix/*`, etc. | ≥ 1 review + CI verde |

- **Nunca** faça push direto em `main` ou `develop`
- **Squash merge** é recomendado para manter o histórico limpo em `develop`
- Delete a branch após o merge

---

## Revisão de código

### Para quem revisa

- Verifique a lógica, não apenas a sintaxe
- Prefira sugestões construtivas com explicação do motivo
- Use os prefixos de comentário:
  - `[bloqueante]` — deve ser corrigido antes do merge
  - `[sugestão]` — melhoria opcional, não bloqueia
  - `[dúvida]` — pergunta para entendimento, não bloqueia
- Aprove apenas quando estiver genuinamente confortável com as mudanças

### Para quem tem o PR revisado

- Responda a todos os comentários antes de pedir re-review
- Use "Resolve conversation" apenas após a mudança ser feita ou a dúvida esclarecida
- Não force-push após revisões iniciadas (dificulta o acompanhamento do diff)

---

## Reportando bugs e sugerindo melhorias

Use os **templates de issue** disponíveis no repositório:

- 🐛 **Bug report:** descreva o comportamento esperado vs. o atual, passos para reproduzir e ambiente
- ✨ **Feature request:** descreva o problema que a feature resolveria e a solução proposta
- 📋 **Task (refinamento):** para detalhamento de tasks do backlog

Antes de abrir uma issue, verifique se já existe uma similar aberta ou fechada.

---

## Dúvidas?

Fale com o time no canal `#matriciamente-dev` ou abra uma issue com a label `question`.

---

*Última atualização: Sprint 0 — Fundação*  
*Baseado em: [Conventional Commits v1.0](https://www.conventionalcommits.org/) · [GitHub Flow](https://docs.github.com/en/get-started/quickstart/github-flow)*
