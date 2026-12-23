"""Descubre las pruebas de src sin mover manage.py de la raíz y les corta la red."""

from unittest.mock import patch

import httpx
from django.conf import settings
from django.test.runner import DiscoverRunner


def _sin_red(transporte, peticion):
    """Sustituye al transporte real de httpx: ninguna prueba sale a internet.

    Lanza el mismo error que una red caída, así que el código se comporta
    como si Red Eléctrica no respondiera. Las pruebas que necesitan datos
    simulan httpx (MockTransport) o la función que descarga los precios.
    """
    raise httpx.ConnectError("Las pruebas no usan la red.", request=peticion)


class DescubridorPruebas(DiscoverRunner):
    """Usa src como punto de partida cuando no se indica una etiqueta de pruebas."""

    def build_suite(self, test_labels=None, **kwargs):
        """Conserva las etiquetas explícitas y busca por defecto en src."""
        return super().build_suite(
            test_labels or [str(settings.BASE_DIR / "src")],
            **kwargs,
        )

    def setup_test_environment(self, **kwargs):
        """Prepara Django para las pruebas y bloquea las peticiones reales."""
        super().setup_test_environment(**kwargs)
        self._bloqueo_red = patch.object(httpx.HTTPTransport, "handle_request", _sin_red)
        self._bloqueo_red.start()

    def teardown_test_environment(self, **kwargs):
        """Devuelve la red a su estado normal al terminar."""
        self._bloqueo_red.stop()
        super().teardown_test_environment(**kwargs)
