"""Lo que el chat guarda en la base de datos: el uso de cada pregunta, sin su texto."""

from django.conf import settings
from django.db import models


class UsoChat(models.Model):
    """Una pregunta respondida: quién, cuándo, cuántos tokens y cuánto ha costado.

    No guarda la pregunta ni la respuesta: la conversación vive en la sesión y
    se borra al salir. Esta tabla sirve para el tope diario (contar las filas
    de hoy de un usuario) y para saber cuánto se gasta.
    """

    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="usos_chat",
    )
    creado = models.DateTimeField(auto_now_add=True)
    modelo = models.CharField(max_length=50, help_text="Modelo con cuyo precio se calculó el coste.")
    peticiones = models.PositiveSmallIntegerField(help_text="Peticiones al modelo: 1, o 2 si usó herramienta.")
    tokens_entrada = models.PositiveIntegerField()
    tokens_salida = models.PositiveIntegerField()
    # Coste del momento: si el precio cambia, las filas antiguas conservan el suyo.
    coste_usd = models.DecimalField(max_digits=12, decimal_places=8)
    herramienta = models.CharField(max_length=50, blank=True, help_text="Vacío si no usó ninguna.")

    class Meta:
        verbose_name = "uso del chat"
        verbose_name_plural = "usos del chat"
        ordering = ["-creado"]
        indexes = [models.Index(fields=["usuario", "creado"])]

    def __str__(self):
        """Texto corto para el administrador."""
        return f"{self.usuario} · {self.creado:%d/%m/%Y %H:%M} · {self.coste_usd} $"
