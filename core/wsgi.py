"""
WSGI config for core project.

It exposes the WSGI callable as a module-level variable named ``application``.

For more information on this file, see
https://docs.djangoproject.com/en/6.0/howto/deployment/wsgi/
"""

import os

from django.core.wsgi import get_wsgi_application

<<<<<<< HEAD
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'core.settings')
=======
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "core.settings")
>>>>>>> f3ab51c7bdb6e8c07be0843f7ab3554aca96eb62

application = get_wsgi_application()
