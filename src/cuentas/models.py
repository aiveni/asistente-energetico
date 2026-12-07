"""Define el usuario propio antes de crear las tablas del proyecto."""

from django.contrib.auth.models import AbstractUser


class Usuario(AbstractUser):
    """Conserva el usuario estándar de Django y permite ampliarlo en el proyecto."""
