#!/usr/bin/env python
"""Django's command-line utility for administrative tasks."""
<<<<<<< HEAD
=======

>>>>>>> f3ab51c7bdb6e8c07be0843f7ab3554aca96eb62
import os
import sys


def main():
    """Run administrative tasks."""
<<<<<<< HEAD
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'core.settings')
=======
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "core.settings")
>>>>>>> f3ab51c7bdb6e8c07be0843f7ab3554aca96eb62
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "Couldn't import Django. Are you sure it's installed and "
            "available on your PYTHONPATH environment variable? Did you "
            "forget to activate a virtual environment?"
        ) from exc
    execute_from_command_line(sys.argv)


<<<<<<< HEAD
if __name__ == '__main__':
=======
if __name__ == "__main__":
>>>>>>> f3ab51c7bdb6e8c07be0843f7ab3554aca96eb62
    main()
