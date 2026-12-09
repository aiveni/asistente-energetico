"""Lee tu archivo de consumos (CSV) y saca el resumen: total, por día y hora punta."""

import csv
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from zoneinfo import ZoneInfo


# Cada registro válido cubre una hora real, también durante los cambios de hora.
MAXIMO_HORAS = 7 * 24


def leer_consumos_csv(archivo):
    """Lee tu archivo de consumos y comprueba que cada hora esté bien y en orden.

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
            desordenados o separados por un hueco, o si se superan 168 horas.
            Los errores de fila indican su posición contando la cabecera
            como la primera fila.
        csv.Error: Si el contenido incumple la sintaxis CSV, por ejemplo
            porque una celda tiene comillas sin cerrar.

    Se exige continuidad entre la primera y la última fila, sin exigir un día
    completo ni rellenar horas con ceros. Las comparaciones se hacen en UTC
    para respetar los cambios de hora. Se admiten hasta 168 intervalos:
    siete días de 24 horas reales, incluyendo la hora completa de la última
    fila. El llamante conserva la responsabilidad de cerrar el archivo.
    """
    lector = csv.DictReader(archivo, strict=True)

    if lector.fieldnames != ["fecha_hora", "consumo_kwh"]:
        raise ValueError("Las columnas deben ser fecha_hora,consumo_kwh.")

    consumos = []
    instantes_vistos = set()
    instante_anterior = None

    for numero, fila in enumerate(lector, start=2):
        if len(consumos) >= MAXIMO_HORAS:
            raise ValueError(
                f"Fila {numero}: el periodo no puede superar "
                f"{MAXIMO_HORAS} horas (7 días)."
            )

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


def _fin_intervalo(inicio):
    """Dice cuándo acaba una hora de consumo, teniendo en cuenta los cambios de hora."""
    return (
        inicio.astimezone(timezone.utc) + timedelta(hours=1)
    ).astimezone(ZoneInfo("Europe/Madrid"))


def resumir_consumos(consumos):
    """Saca las cifras del archivo: total, consumo de cada día y hora de más gasto.

    Args:
        consumos: Lista no vacía, ordenada y continua que devuelve el lector.
            Se reutiliza su validación; esta función no vuelve a validar filas.

    Returns:
        Diccionario con consumo_total_kwh como Decimal, numero_intervalos,
        inicio incluido y fin excluido del periodo, y mayor_consumo con su
        inicio, fin y consumo_kwh. Las fechas conservan Europe/Madrid.
        Incluye consumos_horarios por intervalo y consumos_diarios agrupados
        por fecha local, con energía e intervalos aportados para cada día.
        En empate se elige el primer intervalo, que es el más temprano.
        No modifica los registros recibidos.

    Raises:
        ValueError: Si la lista de consumos está vacía.
    """
    if not consumos:
        raise ValueError("No hay consumos para resumir.")

    mayor = max(consumos, key=lambda registro: registro["consumo_kwh"])
    horarios = []
    diarios = {}
    for registro in consumos:
        inicio = registro["fecha_hora"]
        energia = registro["consumo_kwh"]
        horarios.append({
            "inicio": inicio,
            "fin": _fin_intervalo(inicio),
            "consumo_kwh": energia,
        })
        # La fecha se toma en Madrid: la medianoche UTC puede ser otro día local.
        dia = diarios.setdefault(inicio.date(), {
            "fecha": inicio.date(),
            "consumo_kwh": Decimal("0"),
            "numero_intervalos": 0,
        })
        dia["consumo_kwh"] += energia
        dia["numero_intervalos"] += 1

    return {
        "consumo_total_kwh": sum(
            (registro["consumo_kwh"] for registro in consumos), Decimal("0")
        ),
        "numero_intervalos": len(consumos),
        "consumos_horarios": horarios,
        "consumos_diarios": list(diarios.values()),
        "inicio": consumos[0]["fecha_hora"],
        "fin": _fin_intervalo(consumos[-1]["fecha_hora"]),
        "mayor_consumo": {
            "inicio": mayor["fecha_hora"],
            "fin": _fin_intervalo(mayor["fecha_hora"]),
            "consumo_kwh": mayor["consumo_kwh"],
        },
    }
