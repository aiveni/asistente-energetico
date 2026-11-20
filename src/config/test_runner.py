"""Descubre las pruebas de src sin mover manage.py de la raíz del repositorio."""

from django.conf import settings
from django.test.runner import DiscoverRunner


class DescubridorPruebas(DiscoverRunner):
    """Usa src como punto de partida cuando no se indica una etiqueta de pruebas."""

    def build_suite(self, test_labels=None, **kwargs):
        """Conserva las etiquetas explícitas y busca por defecto en src."""
        return super().build_suite(
            test_labels or [str(settings.BASE_DIR / "src")],
            **kwargs,
        )
