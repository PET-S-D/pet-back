# Manual de Administração — ADMIN (S12-09)

Guia para **Administradores do Sistema**.

## Usuários
- Menu **Usuários** (visível só para ADMIN).
- **Criar**: nome, e-mail (login), perfil e unidade de vínculo.
- **Perfis**: APS, ESPECIALIZADO, GESTOR, ADMIN — definem permissões e fluxo.
- **Desativar** em vez de excluir (preserva o histórico; o usuário inativo não
  faz login).
- Busca e filtros por perfil e situação.

## Unidades (Diretório)
- Menu **Unidades**. ADMIN/GESTOR podem **criar/editar**.
- Campos: nome, tipo, endereço, município/UF, CEP, telefone, horário, **link do
  Maps** (apenas Google Maps / OpenStreetMap / Waze) e **latitude/longitude**
  (opcionais — habilitam mapa e sugestão por proximidade).
- Desmarque **Ativa** para ocultar sem apagar.

## Django Admin
- Disponível em `/admin/` para operações avançadas (com usuário `is_staff`).

## LGPD / Retenção
- **Anonimização de casos antigos** (encerrados além do prazo):
  ```bash
  python manage.py anonimizar_casos --dry-run   # simula
  python manage.py anonimizar_casos             # aplica
  ```
- Prazo padrão: `RETENCAO_CASOS_DIAS` (5 anos). Ideal agendar via cron/Celery.

## Segurança
- Login tem **limite de tentativas** (anti-força-bruta).
- Em produção, garanta HTTPS/HSTS e cookies seguros (ver runbook).
