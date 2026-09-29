"""
Teste de carga do Matrici@mente (S11-06) com Locust.

Simula profissionais autenticando e navegando pelos fluxos mais frequentes
(login, listagem de casos, notificações, unidades e — para gestores —
relatórios). Mede latência e throughput sob concorrência.

Como rodar (fora dos requisitos padrão; instale com `pip install locust`):

    locust -f loadtest/locustfile.py --host http://localhost:8000

Depois abra http://localhost:8089 e defina nº de usuários e ramp-up.
Modo headless (CI/linha de comando):

    locust -f loadtest/locustfile.py --host http://localhost:8000 \
        --headless -u 50 -r 5 -t 1m

Credenciais podem ser sobrescritas por variáveis de ambiente
LOAD_EMAIL / LOAD_SENHA (padrão: usuário de teste gestor).
"""

import os

from locust import HttpUser, between, task

EMAIL = os.environ.get("LOAD_EMAIL", "gestor@test.com")
SENHA = os.environ.get("LOAD_SENHA", "matriz123")


class ProfissionalUser(HttpUser):
    wait_time = between(1, 3)

    def on_start(self):
        """Autentica e guarda o token para as próximas requisições."""
        resp = self.client.post(
            "/api/auth/login/",
            json={"email": EMAIL, "password": SENHA},
            name="POST /auth/login",
        )
        if resp.status_code == 200:
            token = resp.json().get("access")
            self.client.headers.update({"Authorization": f"Bearer {token}"})

    @task(3)
    def listar_casos(self):
        self.client.get("/api/casos/", name="GET /casos")

    @task(1)
    def notificacoes(self):
        self.client.get("/api/notificacoes/", name="GET /notificacoes")

    @task(1)
    def unidades(self):
        self.client.get("/api/auth/unidades/", name="GET /unidades")

    @task(2)
    def relatorio_resumo(self):
        # Gestor/admin: exercita o caminho com cache (S10-05).
        self.client.get("/api/relatorios/resumo/", name="GET /relatorios/resumo")
