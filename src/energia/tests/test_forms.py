"""Pruebas de los selectores horarios y su conversión a enteros para el motor."""

from decimal import Decimal

from django.test import SimpleTestCase

from energia.forms import FranjaForm


class TestFranjaForm(SimpleTestCase):
    """Mantiene el contrato horario al presentar las opciones como horas legibles."""

    def test_horas_seleccionadas_se_convierten_a_enteros(self):
        """Los límites válidos, incluido terminar a las 24, entregan enteros."""
        for inicio, fin in [("0", "2"), ("22", "24"), ("18", "22")]:
            with self.subTest(inicio=inicio, fin=fin):
                formulario = FranjaForm({"fecha": "2026-11-15", "inicio": inicio, "fin": fin})

                self.assertTrue(formulario.is_valid(), formulario.errors.as_text())
                self.assertEqual(formulario.cleaned_data["inicio"], int(inicio))
                self.assertEqual(formulario.cleaned_data["fin"], int(fin))
                self.assertIsInstance(formulario.cleaned_data["inicio"], int)
                self.assertIsInstance(formulario.cleaned_data["fin"], int)

    def test_rechaza_horas_fuera_de_las_opciones(self):
        """Modificar manualmente la URL no permite horas fuera de rango o fraccionarias."""
        casos = [
            ("-1", "22", "inicio"), ("24", "24", "inicio"),
            ("18", "25", "fin"), ("18", "0", "fin"),
            ("18.5", "22", "inicio"), ("texto", "22", "inicio"),
        ]

        for inicio, fin, campo in casos:
            with self.subTest(inicio=inicio, fin=fin):
                formulario = FranjaForm({"fecha": "2026-11-15", "inicio": inicio, "fin": fin})

                self.assertFalse(formulario.is_valid())
                self.assertIn(campo, formulario.errors)

    def test_rechaza_horario_corto_invertido_o_vacio(self):
        """Las opciones válidas por separado deben permitir dos horas en orden."""
        for inicio, fin in [("18", "19"), ("22", "18"), ("18", "18")]:
            with self.subTest(inicio=inicio, fin=fin):
                formulario = FranjaForm({"fecha": "2026-11-15", "inicio": inicio, "fin": fin})

                self.assertFalse(formulario.is_valid())
                self.assertIn("__all__", formulario.errors)


class TestFranjaFormAparato(SimpleTestCase):
    """Duración, potencia y hora pensada: opcionales, con 2 h y 1 kW por defecto."""

    def setUp(self):
        """Una búsqueda base de 18 a 22."""
        self.datos = {"fecha": "2026-11-15", "inicio": "18", "fin": "22"}

    def test_sin_campos_nuevos_usa_dos_horas_y_un_kw(self):
        """Los enlaces antiguos (solo fecha y horario) siguen funcionando."""
        formulario = FranjaForm(self.datos)
        self.assertTrue(formulario.is_valid(), formulario.errors.as_text())
        self.assertEqual(formulario.cleaned_data["duracion"], 2)
        self.assertEqual(formulario.cleaned_data["potencia"], Decimal("1"))
        self.assertIsNone(formulario.cleaned_data["hora_elegida"])

    def test_potencia_con_coma_y_hora_elegida(self):
        """«2,5» se lee como 2.5 kW y la hora pensada llega como entero."""
        formulario = FranjaForm({**self.datos, "duracion": "3", "potencia": "2,5", "hora_elegida": "18"})
        self.assertTrue(formulario.is_valid(), formulario.errors.as_text())
        self.assertEqual(formulario.cleaned_data["duracion"], 3)
        self.assertEqual(formulario.cleaned_data["potencia"], Decimal("2.5"))
        self.assertEqual(formulario.cleaned_data["hora_elegida"], 18)

    def test_una_hora_a_ultima_hora(self):
        """Con duración 1 se puede buscar de 23 a 24."""
        formulario = FranjaForm({**self.datos, "inicio": "23", "fin": "24", "duracion": "1"})
        self.assertTrue(formulario.is_valid(), formulario.errors.as_text())

    def test_rechaza_valores_fuera_de_rango(self):
        """Duración de 1 a 8 y potencia mayor que 0 y de hasta 10 kW."""
        for campo, valor in [("duracion", "0"), ("duracion", "9"), ("potencia", "0"),
                             ("potencia", "10,5"), ("potencia", "abc"), ("hora_elegida", "24")]:
            with self.subTest(campo=campo, valor=valor):
                formulario = FranjaForm({**self.datos, campo: valor})
                self.assertFalse(formulario.is_valid())
                self.assertIn(campo, formulario.errors)

    def test_la_duracion_tiene_que_caber_en_el_horario(self):
        """5 horas no caben entre las 18 y las 22."""
        formulario = FranjaForm({**self.datos, "duracion": "5"})
        self.assertFalse(formulario.is_valid())
        self.assertIn("al menos 5 horas seguidas", formulario.errors["__all__"][0])

    def test_la_hora_elegida_tiene_que_dejar_terminar(self):
        """Empezar a las 21 con 2 horas termina a las 23, fuera del horario."""
        formulario = FranjaForm({**self.datos, "hora_elegida": "21"})
        self.assertFalse(formulario.is_valid())
        self.assertIn("hora_elegida", formulario.errors)
