"""Datos y validaciones de los formularios del planificador y de consumos."""

import csv
from decimal import DecimalException
from io import StringIO
from pathlib import Path

from django import forms
from django.utils import timezone

from .servicios.consumption import leer_consumos_csv, resumir_consumos


MAXIMO_BYTES_CSV = 64 * 1024


class FranjaForm(forms.Form):
    """Recoge una fecha y un horario entero para buscar dos horas consecutivas."""

    fecha = forms.DateField(
        label="Fecha",
        initial=timezone.localdate,
        help_text="El día para el que quieres planificar tu consumo.",
        widget=forms.DateInput(
            attrs={"type": "date"},
            format="%Y-%m-%d",
        ),
    )
    inicio = forms.TypedChoiceField(
        label="Desde",
        choices=[(hora, f"{hora:02d}:00") for hora in range(23)],
        coerce=int,
        initial=18,
        help_text="Puedes empezar a partir de esta hora.",
    )
    fin = forms.TypedChoiceField(
        label="Hasta",
        choices=[(hora, f"{hora:02d}:00") for hora in range(2, 25)],
        coerce=int,
        initial=22,
        help_text="Debes terminar antes o a esta hora. 24:00 es medianoche.",
    )

    def clean(self):
        """Valida la duración tras convertir y comprobar cada campo por separado.

        Solo compara horas que hayan superado su validación individual. El
        horario debe contener dos horas completas dentro de un mismo día.
        """
        datos = super().clean()
        inicio = datos.get("inicio")
        fin = datos.get("fin")

        if inicio is not None and fin is not None:
            if fin - inicio < 2:
                raise forms.ValidationError(
                    "El horario debe permitir al menos dos horas consecutivas."
                )

        return datos


class ConsumosForm(forms.Form):
    """Valida un CSV UTF-8 de hasta 64 KiB y prepara su resumen en memoria."""

    archivo = forms.FileField(
        label="Archivo de consumos",
        help_text="CSV UTF-8, hasta 64 KiB y 168 horas consecutivas.",
        widget=forms.ClearableFileInput(attrs={"accept": ".csv", "aria-describedby": "archivo-ayuda"}),
    )
    estimar_pvpc = forms.BooleanField(
        required=False,
        label="Estimar también el coste con la tarifa regulada (PVPC peninsular)",
        help_text="Si tienes otra tarifa, este importe será solo una referencia, no el coste de tu contrato.",
        widget=forms.CheckboxInput(attrs={"aria-describedby": "pvpc-ayuda"}),
    )

    def clean_archivo(self):
        """Comprueba nombre y tamaño y convierte los bytes en texto UTF-8."""
        archivo = self.cleaned_data["archivo"]
        if Path(archivo.name).suffix.lower() != ".csv":
            raise forms.ValidationError("Selecciona un archivo con extensión .csv.")
        contenido = archivo.read(MAXIMO_BYTES_CSV + 1)
        if archivo.size > MAXIMO_BYTES_CSV or len(contenido) > MAXIMO_BYTES_CSV:
            raise forms.ValidationError("El archivo no puede superar 64 KiB.")
        try:
            texto = contenido.decode("utf-8-sig")
        except UnicodeDecodeError as error:
            raise forms.ValidationError("Guarda el archivo con codificación UTF-8.") from error
        if "\x00" in texto:
            raise forms.ValidationError("El archivo contiene datos que no son texto CSV válido.")
        return texto

    def clean(self):
        """Llama a los servicios y convierte sus errores en mensajes del archivo."""
        datos = super().clean()
        texto = datos.get("archivo")
        if texto is not None:
            try:
                consumos = leer_consumos_csv(StringIO(texto, newline=""))
                datos["resumen"] = resumir_consumos(consumos)
                datos["consumos"] = consumos
            except ValueError as error:
                self.add_error("archivo", str(error))
            except csv.Error:
                self.add_error("archivo", "El contenido no es un CSV válido.")
            except (DecimalException, OverflowError):
                self.add_error("archivo", "Las fechas o cantidades exceden el rango admitido.")
        return datos
