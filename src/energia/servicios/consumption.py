"""Lectura y conversión de archivos de consumo horario independiente de Django."""

import csv
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from zoneinfo import ZoneInfo


def leer_consumos_csv(archivo):
    """Convierte un CSV de texto en registros de consumo horario.

    Args:
        archivo: Flujo de texto ya abierto, con las columnas fecha_hora y
            consumo_kwh. Al abrir un archivo local, usar encoding="utf-8-sig"
            y newline="" para admitir UTF-8 con o sin marca inicial.

    Returns:
        Lista de diccionarios en el orden cronológico del archivo, con
        fecha_hora como datetime en Europe/Madrid y consumo_kwh como Decimal.
        Cada fecha representa el inicio del intervalo de una hora al que
        corresponde la energía consumida.

    Raises:
        ValueError: Si la cabecera, las columnas o los valores no son válidos,
            si no hay registros de consumo, o si los intervalos están repetidos,
            desordenados o separados por un hueco. Los errores de fila indican
            su posición contando la cabecera como la primera fila.

    Se exige continuidad entre la primera y la última fila, sin exigir un día
    completo ni rellenar horas con ceros. Las comparaciones se hacen en UTC
    para respetar los cambios de hora. La duración máxima del periodo sigue
    pendiente. El llamante conserva la responsabilidad de cerrar el archivo.
    """
    lector = csv.DictReader(archivo)

    if lector.fieldnames != ["fecha_hora", "consumo_kwh"]:
        raise ValueError("Las columnas deben ser fecha_hora,consumo_kwh.")

    consumos = []
    instantes_vistos = set()
    instante_anterior = None

    for numero, fila in enumerate(lector, start=2):
        if None in fila or any(valor is None for valor in fila.values()):
            raise ValueError(
                f"Fila {numero}: debe tener exactamente dos columnas."
            )

        try:
            fecha_hora = datetime.fromisoformat(fila["fecha_hora"])
            consumo = Decimal(fila["consumo_kwh"])
        except (ValueError, InvalidOperation) as error:
            raise ValueError(
                f"Fila {numero}: fecha o consumo no válido."
            ) from error

        if fecha_hora.utcoffset() is None:
            raise ValueError(
                f"Fila {numero}: la fecha debe incluir desplazamiento horario."
            )

        fecha_hora = fecha_hora.astimezone(ZoneInfo("Europe/Madrid"))

        if fecha_hora.minute or fecha_hora.second or fecha_hora.microsecond:
            raise ValueError(
                f"Fila {numero}: la fecha debe empezar en una hora exacta."
            )

        if not consumo.is_finite() or consumo < 0:
            raise ValueError(
                f"Fila {numero}: el consumo debe ser finito y no negativo."
            )

        # UTC distingue las dos horas locales iguales del cambio de otoño y
        # permite medir la hora real transcurrida durante el salto de primavera.
        instante = fecha_hora.astimezone(timezone.utc)

        if instante in instantes_vistos:
            raise ValueError(f"Fila {numero}: el intervalo está repetido.")

        if instante_anterior is not None:
            if instante < instante_anterior:
                raise ValueError(
                    f"Fila {numero}: los intervalos deben estar en orden cronológico."
                )

            if instante - instante_anterior != timedelta(hours=1):
                raise ValueError(
                    f"Fila {numero}: Faltan horas entre este intervalo y el anterior."
                )

        instantes_vistos.add(instante)
        instante_anterior = instante

        consumos.append({
            "fecha_hora": fecha_hora,
            "consumo_kwh": consumo,
        })

    if not consumos:
        raise ValueError("El archivo no contiene consumos.")

    return consumos
