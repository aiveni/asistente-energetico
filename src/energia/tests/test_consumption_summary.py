"""Pruebas del resumen de consumos con datos locales y sin Django ni red."""

import unittest
from copy import deepcopy
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from io import StringIO
from pathlib import Path
from zoneinfo import ZoneInfo

from energia.servicios.consumption import leer_consumos_csv, resumir_consumos


class TestResumirConsumos(unittest.TestCase):
    """Comprueba cálculos, cobertura real y conservación de los datos originales."""

    def _leer(self, filas):
        """Prepara registros válidos a partir de filas sintéticas del formato admitido."""
        return leer_consumos_csv(StringIO("fecha_hora,consumo_kwh\n" + filas))

    def test_resume_la_muestra_verificable_a_mano(self):
        """Las cuatro horas suman 2,80 kWh y el máximo corresponde a 19:00–20:00."""
        ruta = Path(__file__).resolve().parent / "data" / "consumption_example.csv"
        with ruta.open(encoding="utf-8-sig", newline="") as archivo:
            consumos = leer_consumos_csv(archivo)

        resumen = resumir_consumos(consumos)

        zona = ZoneInfo("Europe/Madrid")
        self.assertEqual(resumen, {
            "consumo_total_kwh": Decimal("2.80"),
            "numero_intervalos": 4,
            "consumos_diarios": [{
                "fecha": date(2026, 11, 15),
                "consumo_kwh": Decimal("2.80"),
                "numero_intervalos": 4,
            }],
            "consumos_horarios": [
                {
                    "inicio": datetime(2026, 11, 15, hora, tzinfo=zona),
                    "fin": datetime(2026, 11, 15, hora + 1, tzinfo=zona),
                    "consumo_kwh": Decimal(energia),
                }
                for hora, energia in [(18, "0.40"), (19, "1.20"), (20, "0.80"), (21, "0.40")]
            ],
            "inicio": datetime(2026, 11, 15, 18, tzinfo=zona),
            "fin": datetime(2026, 11, 15, 22, tzinfo=zona),
            "mayor_consumo": {
                "inicio": datetime(2026, 11, 15, 19, tzinfo=zona),
                "fin": datetime(2026, 11, 15, 20, tzinfo=zona),
                "consumo_kwh": Decimal("1.20"),
            },
        })
        self.assertIsInstance(resumen["consumo_total_kwh"], Decimal)

    def test_rechaza_una_lista_vacia(self):
        """La ausencia de datos no representa un periodo medido con consumo cero."""
        with self.assertRaisesRegex(ValueError, "No hay consumos"):
            resumir_consumos([])

    def test_en_empates_elige_la_primera_hora_tambien_con_ceros(self):
        """El empate conserva el primer intervalo y el consumo cero sigue siendo válido."""
        for cantidad in ["0", "0.10"]:
            with self.subTest(cantidad=cantidad):
                consumos = self._leer(
                    f"2026-11-15T18:00:00+01:00,{cantidad}\n"
                    f"2026-11-15T19:00:00+01:00,{cantidad}\n"
                )
                resumen = resumir_consumos(consumos)
                self.assertEqual(resumen["mayor_consumo"]["inicio"].hour, 18)
                self.assertEqual(resumen["consumo_total_kwh"], Decimal(cantidad) * 2)

    def test_un_intervalo_cubre_la_hora_completa_hasta_medianoche(self):
        """Una sola fila a las 23:00 cubre hasta las 00:00 del día siguiente."""
        resumen = resumir_consumos(self._leer("2026-11-15T23:00:00+01:00,0.10\n"))
        self.assertEqual(resumen["numero_intervalos"], 1)
        self.assertEqual(resumen["consumo_total_kwh"], Decimal("0.10"))
        self.assertEqual(resumen["fin"].isoformat(), "2026-11-16T00:00:00+01:00")
        self.assertEqual(resumen["mayor_consumo"]["fin"], resumen["fin"])

    def test_el_final_respeta_la_hora_real_en_ambos_cambios_de_hora(self):
        """El final suma una hora real aunque el reloj local salte o repita una hora."""
        casos = [
            ("2026-03-29T01:00:00+01:00", "2026-03-29T03:00:00+02:00"),
            ("2026-10-25T02:00:00+02:00", "2026-10-25T02:00:00+01:00"),
        ]
        for inicio, fin in casos:
            with self.subTest(inicio=inicio):
                resumen = resumir_consumos(self._leer(f"{inicio},0.40\n"))
                esperado = datetime.fromisoformat(fin).astimezone(timezone.utc)
                for fecha_fin in [resumen["fin"], resumen["mayor_consumo"]["fin"]]:
                    self.assertEqual(fecha_fin.astimezone(timezone.utc), esperado)
                    self.assertEqual(fecha_fin.isoformat(), fin)
                    self.assertEqual(fecha_fin.tzinfo, ZoneInfo("Europe/Madrid"))

    def test_no_modifica_los_registros_ni_comparte_diccionarios(self):
        """Preparar o editar el resumen no cambia el consumo original del usuario."""
        consumos = self._leer("2026-11-15T18:00:00+01:00,0.40\n")
        originales = deepcopy(consumos)

        resumen = resumir_consumos(consumos)
        self.assertEqual(consumos, originales)
        resumen["mayor_consumo"]["consumo_kwh"] = Decimal("999")
        resumen["consumos_horarios"][0]["consumo_kwh"] = Decimal("999")
        resumen["consumos_diarios"][0]["consumo_kwh"] = Decimal("999")
        self.assertEqual(consumos, originales)

    def test_agrupa_dias_parciales_y_conserva_ceros_y_energia(self):
        """Cada fecha local agrupa solo sus horas aportadas y conserva el total original."""
        resumen = resumir_consumos(self._leer(
            "2026-11-15T23:00:00+01:00,0.10\n"
            "2026-11-16T00:00:00+01:00,0.20\n"
            "2026-11-16T01:00:00+01:00,0\n"
        ))
        self.assertEqual(resumen["consumos_diarios"], [
            {"fecha": date(2026, 11, 15), "consumo_kwh": Decimal("0.10"), "numero_intervalos": 1},
            {"fecha": date(2026, 11, 16), "consumo_kwh": Decimal("0.20"), "numero_intervalos": 2},
        ])
        self.assertEqual([fila["consumo_kwh"] for fila in resumen["consumos_horarios"]],
                         [Decimal("0.10"), Decimal("0.20"), Decimal("0")])
        for clave in ["consumos_diarios", "consumos_horarios"]:
            self.assertEqual(sum(fila["consumo_kwh"] for fila in resumen[clave]), Decimal("0.30"))
        self.assertEqual(resumen["consumo_total_kwh"], Decimal("0.30"))

    def test_dias_completos_de_23_y_25_horas_se_agrupan_en_madrid(self):
        """Los cambios de hora conservan cada intervalo y agrupan por fecha local, no UTC."""
        casos = [
            (datetime(2026, 3, 28, 23, tzinfo=timezone.utc), 23, date(2026, 3, 29)),
            (datetime(2026, 10, 24, 22, tzinfo=timezone.utc), 25, date(2026, 10, 25)),
        ]
        zona = ZoneInfo("Europe/Madrid")
        for inicio, cantidad, fecha in casos:
            with self.subTest(fecha=fecha):
                filas = "".join(
                    f"{(inicio + timedelta(hours=paso)).astimezone(zona).isoformat()},0.10\n"
                    for paso in range(cantidad)
                )
                resumen = resumir_consumos(self._leer(filas))
                esperado = Decimal("0.10") * cantidad
                self.assertEqual(resumen["consumos_diarios"], [{
                    "fecha": fecha, "consumo_kwh": esperado, "numero_intervalos": cantidad,
                }])
                horarios = resumen["consumos_horarios"]
                self.assertEqual(len(horarios), cantidad)
                self.assertEqual(sum(fila["consumo_kwh"] for fila in horarios), esperado)
                self.assertEqual(resumen["consumo_total_kwh"], esperado)
                for paso, fila in enumerate(horarios):
                    self.assertEqual(fila["inicio"].astimezone(timezone.utc), inicio + timedelta(hours=paso))
                    self.assertEqual(fila["fin"].astimezone(timezone.utc), inicio + timedelta(hours=paso + 1))
