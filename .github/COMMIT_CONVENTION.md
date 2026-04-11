# Convenção de Commits

Este projeto segue o padrão [Conventional Commits](https://www.conventionalcommits.org/).

## Formato

```
<tipo>: <descrição curta>
```

## Tipos

| Tipo       | Uso                                        |
|------------|--------------------------------------------|
| `feat`     | Nova funcionalidade                        |
| `fix`      | Correção de bug                            |
| `chore`    | Tarefas de manutenção/configuração         |
| `docs`     | Documentação                               |
| `style`    | Formatação (sem mudança de lógica)         |
| `refactor` | Refatoração de código                      |
| `test`     | Adição ou correção de testes               |
| `ci`       | Mudanças no pipeline de CI/CD              |

## Exemplos

```
feat: adiciona endpoint de listagem de pets
fix: corrige validação de e-mail no registro
chore: configura docker-compose inicial
docs: atualiza README com instruções de setup
refactor: extrai lógica de autenticação para serviço
test: adiciona testes para endpoint de criação de pet
ci: adiciona job de lint no workflow
```

## Estratégia de Branches

```
main        ← produção (protegida, somente via Pull Request)
develop     ← integração contínua
feat/*      ← novas features  (ex: feat/cadastro-pet)
fix/*       ← correções       (ex: fix/login-bug)
```
