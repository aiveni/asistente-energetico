"""Datos y validaciones de los formularios del planificador, de consumos y de la factura."""

import csv
from decimal import Decimal, DecimalException
from io import StringIO
from pathlib import Path

from django import forms
from django.utils import timezone

from .servicios.consumption import leer_consumos_csv, resumir_consumos
from .servicios.motor import DURACION_MAXIMA, DURACION_MINIMA, POTENCIA_MAXIMA, POTENCIA_POR_DEFECTO


MAXIMO_BYTES_CSV = 64 * 1024


DURACION_POR_DEFECTO = 2


def _texto_horas(horas):
    """Escribe «1 hora» o «N horas» para los mensajes del formulario."""
    return "1 hora" if horas == 1 else f"{horas} horas"


class FranjaForm(forms.Form):
    """Formulario del planificador: qué día, entre qué horas y qué aparato quieres usar.

    Duración, potencia y hora pensada son opcionales: sin ellas se buscan 2 horas
    para 1 kW, como antes, y los enlaces antiguos siguen funcionando.
    """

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
        choices=[(hora, f"{hora:02d}:00") for hora in range(24)],
        coerce=int,
        initial=18,
        help_text="Puedes empezar a partir de esta hora.",
    )
    fin = forms.TypedChoiceField(
        label="Hasta",
        choices=[(hora, f"{hora:02d}:00") for hora in range(1, 25)],
        coerce=int,
        initial=22,
        help_text="Debes terminar antes o a esta hora. 24:00 es medianoche.",
    )
    duracion = forms.TypedChoiceField(
        label="¿Cuánto dura?",
        choices=[(horas, _texto_horas(horas)) for horas in range(DURACION_MINIMA, DURACION_MAXIMA + 1)],
        coerce=int,
        initial=DURACION_POR_DEFECTO,
        required=False,
        empty_value=None,
        help_text="Horas seguidas que funciona el aparato.",
        # Los botones de aparato de la plantilla cambian este valor con Alpine.
        # Si se cambia a mano, ya no hay aparato marcado.
        widget=forms.Select(attrs={"x-model": "duracion", "@change": "aparato = ''"}),
    )
    potencia = forms.DecimalField(
        label="Potencia (kW)",
        initial=POTENCIA_POR_DEFECTO,
        required=False,
        min_value=Decimal("0.01"),
        max_value=POTENCIA_MAXIMA,
        max_digits=5,
        decimal_places=2,
        localize=True,
        help_text="Está en la etiqueta del aparato. Si no la sabes, deja 1 kW.",
        widget=forms.TextInput(attrs={"inputmode": "decimal", "placeholder": "1"}),
        error_messages={
            "invalid": "Introduce una potencia válida, por ejemplo 2,5.",
            "min_value": "Indica una potencia mayor que cero.",
            "max_value": f"La potencia no puede superar {POTENCIA_MAXIMA} kW.",
            "max_digits": "La potencia es demasiado grande.",
            "max_decimal_places": "Usa como máximo dos decimales.",
        },
    )
    hora_elegida = forms.TypedChoiceField(
        label="¿A qué hora pensabas ponerlo? (opcional)",
        choices=[("", "No tengo una hora pensada")] + [(hora, f"{hora:02d}:00") for hora in range(24)],
        coerce=int,
        required=False,
        empty_value=None,
        help_text="Si la eliges, te decimos cuánto ahorras con la mejor franja.",
    )

    def clean(self):
        """Pone los valores por defecto y comprueba que todo quepa en el horario.

        Solo compara campos que hayan superado su validación individual. El
        horario debe contener la duración completa dentro de un mismo día, y la
        hora pensada debe dejar terminar el aparato dentro del horario.
        """
        datos = super().clean()
        if datos.get("duracion") is None and "duracion" not in self.errors:
            datos["duracion"] = DURACION_POR_DEFECTO
        if datos.get("potencia") is None and "potencia" not in self.errors:
            datos["potencia"] = POTENCIA_POR_DEFECTO

        inicio = datos.get("inicio")
        fin = datos.get("fin")
        duracion = datos.get("duracion")
        hora_elegida = datos.get("hora_elegida")

        if inicio is not None and fin is not None and duracion is not None:
            if fin - inicio < duracion:
                raise forms.ValidationError(
                    f"El horario debe permitir al menos {_texto_horas(duracion)} seguidas."
                )
            if hora_elegida is not None and not inicio <= hora_elegida <= fin - duracion:
                self.add_error(
                    "hora_elegida",
                    f"Empezando a las {hora_elegida:02d}:00, el aparato no termina dentro de tu horario.",
                )

        return datos


class DesplazamientoForm(forms.Form):
    """Formulario del «¿y si...?»: cuántos kWh mueves, desde qué hora y a cuál."""

    contexto = forms.CharField(widget=forms.HiddenInput, max_length=150_000)
    origen = forms.TypedChoiceField(label="¿De qué hora moverías consumo?", coerce=int)
    destino = forms.TypedChoiceField(label="¿A qué hora lo moverías?", coerce=int)
    energia_kwh = forms.DecimalField(
        label="¿Cuánta energía puedes mover? (kWh)",
        min_value=Decimal("0.000001"), max_digits=12, decimal_places=6, localize=True,
        help_text="Por ejemplo, 0,40 kWh. No puede superar el consumo de la hora de origen.",
        widget=forms.TextInput(attrs={"inputmode": "decimal", "placeholder": "0,40"}),
        error_messages={
            "invalid": "Introduce una cantidad válida, por ejemplo 0,40.",
            "min_value": "Indica una cantidad mayor que cero.",
            "max_digits": "La cantidad es demasiado grande.",
            "max_decimal_places": "Usa como máximo seis decimales.",
        },
    )
    confirmar_flexibilidad = forms.BooleanField(
        label="Esta parte del consumo podría realizarse en la hora elegida.",
        help_text="Solo tú puedes indicar qué consumo es flexible; la herramienta no identifica aparatos.",
        error_messages={"required": "Indica si realmente puedes mover esta parte del consumo."},
    )

    def __init__(self, consumos, *args, **kwargs):
        """Ofrece solo las horas del archivo e indica su consumo original."""
        super().__init__(*args, **kwargs)
        self.consumos = consumos
        opciones = [("", "Elige una hora del archivo")]
        opciones.extend(
            (indice, f'{fila["fecha_hora"]:%d/%m/%Y %H:%M} — {str(fila["consumo_kwh"]).replace(".", ",")} kWh')
            for indice, fila in enumerate(consumos)
        )
        self.fields["origen"].choices = opciones
        self.fields["destino"].choices = opciones

    def clean(self):
        """Presenta errores comprensibles para horas iguales o cantidad no disponible."""
        datos = super().clean()
        origen, destino = datos.get("origen"), datos.get("destino")
        cantidad = datos.get("energia_kwh")
        if origen is not None and destino is not None and origen == destino:
            self.add_error("destino", "Elige una hora diferente de la de origen.")
        if origen is not None and cantidad is not None:
            if cantidad > self.consumos[origen]["consumo_kwh"]:
                self.add_error("energia_kwh", "No puedes mover más energía de la que consumiste en esa hora.")
        return datos


class ConsumosForm(forms.Form):
    """Formulario para subir tu archivo de consumos (CSV pequeño, hasta 64 KiB)."""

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


TARIFAS = [
    ("pvpc", "PVPC (tarifa regulada)"),
    ("periodos", "Mercado libre con un precio para cada periodo"),
    ("unico", "Precio único o tarifa plana"),
    ("no_se", "No lo sé"),
]
PORCENTAJES = [("10", "10 %"), ("20", "20 %"), ("30", "30 %")]
DIAS_MINIMOS_FACTURA = 7
DIAS_MAXIMOS_FACTURA = 70


def _campo_decimal(etiqueta, ayuda, ejemplo):
    """Crea un campo de número con coma decimal, opcional y mayor o igual que cero."""
    return forms.DecimalField(
        label=etiqueta, help_text=ayuda, required=False,
        min_value=Decimal("0"), max_digits=12, decimal_places=6, localize=True,
        widget=forms.TextInput(attrs={"inputmode": "decimal", "placeholder": ejemplo}),
        error_messages={
            "invalid": f"Escribe un número, por ejemplo {ejemplo}.",
            "min_value": "No puede ser negativo.",
            "max_digits": "El número es demasiado grande.",
            "max_decimal_places": "Usa como máximo seis decimales.",
        },
    )


class FacturaForm(forms.Form):
    """Formulario «revisa tu factura»: tarifa, kWh de cada periodo y fechas.

    Qué se pide depende de la tarifa: el PVPC necesita las fechas (los precios
    salen de Red Eléctrica), el mercado libre necesita los tres precios de la
    factura y «No lo sé» no pide nada más.
    """

    tarifa = forms.ChoiceField(label="¿Qué tarifa tienes?", choices=TARIFAS,
                               initial="pvpc",
                               # Alpine muestra solo los campos de la tarifa elegida.
                               widget=forms.RadioSelect(attrs={"x-model": "tarifa"}))
    kwh_punta = _campo_decimal("Punta (P1)", "Las horas más caras.", "120")
    kwh_llano = _campo_decimal("Llano (P2)", "Las horas intermedias.", "80")
    kwh_valle = _campo_decimal("Valle (P3)", "Noches y fines de semana.", "200")
    fecha_inicio = forms.DateField(
        label="Desde", required=False,
        widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
    )
    fecha_fin = forms.DateField(
        label="Hasta", required=False,
        widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
    )
    precio_punta = _campo_decimal("Precio punta (€/kWh)", "", "0,18")
    precio_llano = _campo_decimal("Precio llano (€/kWh)", "", "0,14")
    precio_valle = _campo_decimal("Precio valle (€/kWh)", "", "0,09")
    porcentaje = forms.TypedChoiceField(
        label="¿Cuánto consumo de punta podrías mover a valle?",
        choices=PORCENTAJES, coerce=Decimal, initial="20",
        help_text="Por ejemplo, poner la lavadora o el lavavajillas por la noche.",
    )

    def clean(self):
        """Exige solo los datos que necesita la tarifa elegida."""
        datos = super().clean()
        tarifa = datos.get("tarifa")
        if tarifa in (None, "no_se"):
            return datos

        requeridos = ["kwh_punta", "kwh_llano", "kwh_valle"]
        if tarifa == "pvpc":
            requeridos += ["fecha_inicio", "fecha_fin"]
        elif tarifa == "periodos":
            requeridos += ["precio_punta", "precio_llano", "precio_valle"]
        for campo in requeridos:
            if datos.get(campo) is None and campo not in self.errors:
                self.add_error(campo, "Este dato hace falta para tu tarifa.")

        if all(datos.get(c) is not None for c in ("kwh_punta", "kwh_llano", "kwh_valle")):
            if datos["kwh_punta"] + datos["kwh_llano"] + datos["kwh_valle"] <= 0:
                self.add_error(None, "Escribe al menos un consumo mayor que cero.")

        if tarifa == "pvpc":
            self._validar_fechas(datos)
        return datos

    def _validar_fechas(self, datos):
        """Las fechas de una factura: ya pasadas, en orden y de 7 a 70 días."""
        inicio, fin = datos.get("fecha_inicio"), datos.get("fecha_fin")
        if inicio is None or fin is None:
            return
        dias = (fin - inicio).days + 1
        if fin < inicio:
            self.add_error("fecha_fin", "Tiene que ser posterior a la fecha de inicio.")
        elif fin >= timezone.localdate():
            self.add_error("fecha_fin", "Usa una fecha ya pasada: tu factura es de días anteriores.")
        elif dias < DIAS_MINIMOS_FACTURA:
            self.add_error("fecha_fin", f"Las fechas deben cubrir al menos {DIAS_MINIMOS_FACTURA} días.")
        elif dias > DIAS_MAXIMOS_FACTURA:
            self.add_error("fecha_fin", f"Las fechas pueden cubrir como mucho {DIAS_MAXIMOS_FACTURA} días.")
