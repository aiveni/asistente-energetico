#!/usr/bin/env python
"""Ejecuta comandos del proyecto Django, como check, test y runserver."""
import os
import sys
from pathlib import Path


def main():
    """Carga la configuración del proyecto y delega los argumentos en Django."""
    # Las apps viven en src, mientras este punto de entrada sigue en la raíz.
    sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "Couldn't import Django. Are you sure it's installed and "
            "available on your PYTHONPATH environment variable? Did you "
            "forget to activate a virtual environment?"
        ) from exc
    execute_from_command_line(sys.argv)


if __name__ == '__main__':
    main()
