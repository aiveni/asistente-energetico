"""Pruebas del formato de las respuestas del chat (negritas y enlaces)."""

from django.template import Context, Template
from django.test import SimpleTestCase

from asistente.templatetags.chat_format import formato_chat


class TestFormatoChat(SimpleTestCase):
    """El Markdown del modelo se ve bien sin abrir la puerta a HTML."""

    def test_negrita(self):
        """**120 kWh** se ve en negrita, sin asteriscos."""
        self.assertEqual(formato_chat("Gastas **120 kWh** en punta."),
                         "Gastas <strong>120 kWh</strong> en punta.")

    def test_enlace(self):
        """[texto](url) es un enlace que se abre aparte."""
        html = formato_chat("Fuente: [BOE](https://www.boe.es/buscar/act.php?id=BOE-A-2020-1066&p=1).")
        self.assertEqual(html, 'Fuente: <a href="https://www.boe.es/buscar/act.php?id=BOE-A-2020-1066&amp;p=1" '
                               'target="_blank" rel="noopener noreferrer">BOE</a>.')

    def test_html_del_modelo_se_escapa(self):
        """Si el modelo (o un apunte manipulado) escribe HTML, se ve como texto."""
        self.assertEqual(formato_chat('<script>alert(1)</script> **<b>x</b>**'),
                         "&lt;script&gt;alert(1)&lt;/script&gt; <strong>&lt;b&gt;x&lt;/b&gt;</strong>")

    def test_solo_enlaces_http(self):
        """Un enlace javascript: se queda como texto."""
        self.assertEqual(formato_chat("[pulsa](javascript:alert(1))"), "[pulsa](javascript:alert(1))")

    def test_comillas_en_la_url_no_rompen_el_atributo(self):
        """Unas comillas dentro de la URL quedan escapadas dentro de href."""
        html = formato_chat('[x](https://a.es/"onmouseover="alert(1))')
        self.assertNotIn('"onmouseover', html)

    def test_en_la_plantilla(self):
        """El filtro se carga con {% load chat_format %}."""
        html = Template("{% load chat_format %}{{ texto|formato_chat }}").render(Context({"texto": "**sí**"}))
        self.assertEqual(html, "<strong>sí</strong>")
