"""Pruebas del cálculo de franjas con precios ficticios y sin acceso a red."""

import unittest
from decimal import Decimal

from energia.servicios.motor import buscar_mejor_franja, comparar_con_hora, coste_franja


class TestBuscarMejorFranja(unittest.TestCase):
    """Comprueba la elección de franja y el respeto del horario permitido."""

    def setUp(self):
        """Prepara un diccionario de precios independiente para cada prueba."""
        self.precios = {
            18: Decimal("0.20"),
            19: Decimal("0.12"),
            20: Decimal("0.08"),
            21: Decimal("0.15"),
        }

    def test_elige_la_pareja_mas_barata(self):
        """Entre las 18 y las 22, elige 19–21 con un coste de 0,20 euros."""
        resultado = buscar_mejor_franja(self.precios, 18, 22)

        self.assertEqual(resultado, (19, Decimal("0.20")))

    def test_respeta_el_horario(self):
        """Elige 20–22 cuando la franja global más barata queda fuera del horario."""
        resultado = buscar_mejor_franja(self.precios, 20, 22)

        self.assertEqual(resultado, (20, Decimal("0.23")))

    def test_rechaza_un_horario_demasiado_corto(self):
        """Exige un horario que permita completar dos horas consecutivas."""
        with self.assertRaises(ValueError):
            buscar_mejor_franja(self.precios, 18, 19)

    def test_no_junta_horas_separadas(self):
        """No combina dos horas baratas que no sean consecutivas."""
        precios = {
            18: Decimal("0.01"),
            19: Decimal("0.50"),
            20: Decimal("0.40"),
            21: Decimal("0.02"),
        }

        resultado = buscar_mejor_franja(precios, 18, 22)

        self.assertEqual(resultado, (20, Decimal("0.42")))

    def test_en_empate_elige_la_primera_franja(self):
        """Conserva la franja más temprana cuando los costes empatan."""
        precios = {
            18: Decimal("0.10"),
            19: Decimal("0.10"),
            20: Decimal("0.10"),
        }

        resultado = buscar_mejor_franja(precios, 18, 21)

        self.assertEqual(resultado, (18, Decimal("0.20")))

    def test_rechaza_precios_incompletos(self):
        """Rechaza el cálculo si falta un precio del horario solicitado."""
        del self.precios[20]

        with self.assertRaises(ValueError):
            buscar_mejor_franja(self.precios, 18, 22)


class TestDuracionYPotencia(unittest.TestCase):
    """Comprueba franjas de 1 a 8 horas y aparatos de distinta potencia."""

    def setUp(self):
        """Precios de 0 a 23 con un valle claro de 3 a 6."""
        self.precios = {hora: Decimal("0.20") for hora in range(24)}
        for hora in (3, 4, 5):
            self.precios[hora] = Decimal("0.05")

    def test_una_hora(self):
        """Con duración 1 elige la primera hora barata."""
        self.assertEqual(buscar_mejor_franja(self.precios, 0, 24, duracion=1), (3, Decimal("0.05")))

    def test_tres_horas_encuentra_el_valle_entero(self):
        """Con duración 3 elige 3–6 y suma los tres precios."""
        self.assertEqual(buscar_mejor_franja(self.precios, 0, 24, duracion=3), (3, Decimal("0.15")))

    def test_ocho_horas_justas_en_el_horario(self):
        """Si el horario mide lo mismo que la duración, solo hay una franja posible."""
        self.assertEqual(buscar_mejor_franja(self.precios, 10, 18, duracion=8), (10, Decimal("1.60")))

    def test_la_potencia_multiplica_el_coste_pero_no_cambia_la_franja(self):
        """Un aparato de 2,5 kW cuesta 2,5 veces más en la misma franja."""
        resultado = buscar_mejor_franja(self.precios, 0, 24, duracion=3, potencia=Decimal("2.5"))

        self.assertEqual(resultado, (3, Decimal("0.375")))

    def test_acepta_potencia_entera(self):
        """Una potencia entera se trata como Decimal."""
        self.assertEqual(coste_franja(self.precios, 3, duracion=2, potencia=2), Decimal("0.20"))

    def test_rechaza_duraciones_fuera_de_rango(self):
        """Solo admite de 1 a 8 horas enteras."""
        for duracion in (0, 9, 2.5, True):
            with self.subTest(duracion=duracion), self.assertRaises(ValueError):
                buscar_mejor_franja(self.precios, 0, 24, duracion=duracion)

    def test_rechaza_potencias_no_validas(self):
        """Rechaza cero, negativas, más de 10 kW y float, que no es exacto."""
        for potencia in (0, Decimal("-1"), Decimal("10.1"), 1.5, True):
            with self.subTest(potencia=potencia), self.assertRaises(ValueError):
                buscar_mejor_franja(self.precios, 0, 24, potencia=potencia)

    def test_rechaza_horario_mas_corto_que_la_duracion(self):
        """Un horario de 3 horas no sirve para un aparato de 4."""
        with self.assertRaises(ValueError):
            buscar_mejor_franja(self.precios, 18, 21, duracion=4)

    def test_coste_franja_rechaza_franjas_que_cruzan_medianoche(self):
        """Una franja de 2 horas no puede empezar a las 23."""
        with self.assertRaises(ValueError):
            coste_franja(self.precios, 23, duracion=2)


class TestCompararConHora(unittest.TestCase):
    """Comprueba la comparación entre la hora elegida y la más barata."""

    def setUp(self):
        """Precios de 0 a 23 con un valle de 3 a 6 y una punta a las 20."""
        self.precios = {hora: Decimal("0.20") for hora in range(24)}
        for hora in (3, 4, 5):
            self.precios[hora] = Decimal("0.05")
        self.precios[20] = Decimal("0.30")

    def test_calcula_el_ahorro(self):
        """Lavadora de 2 kW y 2 h: a las 20 cuesta 1,00 €; a las 3, 0,20 €."""
        resultado = comparar_con_hora(self.precios, 0, 24, 20, duracion=2, potencia=2)

        self.assertEqual(resultado, {
            "mejor_inicio": 3,
            "coste_mejor": Decimal("0.20"),
            "hora_elegida": 20,
            "coste_elegida": Decimal("1.00"),
            "ahorro": Decimal("0.80"),
        })

    def test_sin_ahorro_si_ya_eliges_la_mejor(self):
        """Si la hora elegida es la más barata, el ahorro es cero."""
        resultado = comparar_con_hora(self.precios, 0, 24, 3, duracion=3)

        self.assertEqual(resultado["ahorro"], Decimal("0"))

    def test_rechaza_una_hora_que_no_cabe_en_el_horario(self):
        """Con horario 18–22 y 2 horas, empezar a las 21 se sale del horario."""
        with self.assertRaises(ValueError):
            comparar_con_hora(self.precios, 18, 22, 21, duracion=2)
