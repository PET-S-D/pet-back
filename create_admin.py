import django, os

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "core.settings")
django.setup()
from accounts.models import User

if not User.objects.filter(email="admin@test.com").exists():
    User.objects.create_superuser(
        email="admin@test.com",
        username="admin",
        password="admin123",
        first_name="Admin",
        last_name="Sistema",
        perfil="ADMIN",
    )
    print("Admin criado")
else:
    print("Admin ja existe")
