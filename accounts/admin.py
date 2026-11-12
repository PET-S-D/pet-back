from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.utils.translation import gettext_lazy as _
from .models import Disponibilidade, Especialidade, Territorio, Unidade, User


@admin.register(Especialidade)
class EspecialidadeAdmin(admin.ModelAdmin):
    search_fields = ("nome",)


@admin.register(Territorio)
class TerritorioAdmin(admin.ModelAdmin):
    search_fields = ("nome",)


@admin.register(Disponibilidade)
class DisponibilidadeAdmin(admin.ModelAdmin):
    list_display = ("usuario", "dia_semana", "hora_inicio", "hora_fim")
    list_filter = ("dia_semana",)
    search_fields = ("usuario__first_name", "usuario__last_name", "usuario__email")


@admin.register(Unidade)
class UnidadeAdmin(admin.ModelAdmin):
    filter_horizontal = ("especialidades",)
    list_display = ("nome", "tipo", "municipio", "uf", "ativa")
    list_filter = ("tipo", "ativa", "uf")
    search_fields = ("nome", "municipio", "endereco")
    fieldsets = (
        (None, {"fields": ("nome", "tipo", "ativa")}),
        (
            "Localização (GEO-A)",
            {
                "fields": (
                    "endereco",
                    ("municipio", "uf", "cep"),
                    "maps_url",
                    ("latitude", "longitude"),
                ),
                "description": (
                    "Cole o link do Maps da unidade. Latitude/longitude são "
                    "opcionais e habilitam mapa e proximidade no futuro."
                ),
            },
        ),
        ("Contato", {"fields": ("telefone", "horario")}),
        ("Atuação", {"fields": ("especialidades",)}),
        (
            "Área de cobertura",
            {"fields": ("territorio", "mapa_cobertura", "area_abrangencia")},
        ),
    )


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    """
    Admin customizado para o modelo User do Matrici@mente.
    Estende o UserAdmin padrão do Django adicionando os campos
    específicos da plataforma: perfil.
    """

    # ── Listagem ─────────────────────────────────────────────────────────
    list_display = (
        "email",
        "get_full_name",
        "perfil",
        "is_active",
        "date_joined",
    )
    list_filter = ("perfil", "is_active")
    search_fields = ("email", "first_name", "last_name")
    ordering = ("first_name", "last_name")

    # ── Formulário de edição ─────────────────────────────────────────────
    fieldsets = (
        (None, {"fields": ("email", "password")}),
        (
            _("Informações pessoais"),
            {"fields": ("first_name", "last_name", "username")},
        ),
        (
            "Perfil Matrici@mente",
            {
                "fields": ("perfil", "unidade", "receber_emails"),
                "description": (
                    "Perfil determina as permissões e o fluxo do profissional. "
                ),
            },
        ),
        (
            _("Permissões"),
            {
                "fields": (
                    "is_active",
                    "is_staff",
                    "is_superuser",
                    "groups",
                    "user_permissions",
                ),
                "classes": ("collapse",),
            },
        ),
        (_("Datas importantes"), {"fields": ("last_login", "date_joined")}),
    )

    # ── Formulário de criação ────────────────────────────────────────────
    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": (
                    "email",
                    "username",
                    "first_name",
                    "last_name",
                    "perfil",
                    "unidade",
                    "password1",
                    "password2",
                ),
            },
        ),
    )

    # ── Ações customizadas ───────────────────────────────────────────────#
    actions = ["ativar_usuarios", "desativar_usuarios"]

    @admin.action(description="Ativar usuários selecionados")
    def ativar_usuarios(self, request, queryset):
        count = queryset.update(is_active=True)
        self.message_user(request, f"{count} usuário(s) ativado(s).")

    @admin.action(description="Desativar usuários selecionados (RF04)")
    def desativar_usuarios(self, request, queryset):
        """
        Inativa o usuário sem excluir seu histórico (RF04).
        Usuários inativos não conseguem fazer login.
        """
        count = queryset.update(is_active=False)
        self.message_user(request, f"{count} usuário(s) desativado(s).")
