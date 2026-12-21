"""Pruebas de la recta por mínimos cuadrados (HU-08, TI-08.2).

Se escriben antes del código (regla 3.6 del PLAN), con los valores exactos
de los casos de prueba CP-01, CP-02, CP-04 y CP-14. Los datos de los casos
solo pueden estar aquí y en fixtures/ (regla 3.3).

Se usa SimpleTestCase porque las funciones de calculos son puras: si alguna
consultara la base de datos, la prueba fallaría.
"""

from decimal import ROUND_HALF_UP, Decimal

from django.test import SimpleTestCase

from calculos.servicios import (
    MINIMO_PERIODOS,
    HistorialInvalido,
    calcular_recta,
    serie_total,
    validar_historial,
)

CUATRO_DECIMALES = Decimal("0.0001")

# Caso 1 (sección 6.1): unidades mensuales de enero a mayo.
CASO_1_SERIE = [850, 920, 980, 1080, 1170]

# Caso 2 (sección 6.2): unidades trimestrales por línea.
CASO_2_JUGO = [84, 92, 91, 102, 108, 112]
CASO_2_AGUA = [42, 46, 46, 51, 54, 57]
CASO_2_SNACKS = [84, 92, 91, 102, 108, 112]
CASO_2_SERIE = [210, 230, 228, 255, 270, 281]

# CP-04: historial con 4 periodos.
CP_04_SERIE = [850, 920, 980, 1080]

# CP-14: historial constante.
CP_14_SERIE = [100, 100, 100, 100, 100]


def a_cuatro_decimales(valor):
    """Redondea como se muestra en pantalla: 4 decimales, 0,5 sube."""
    return valor.quantize(CUATRO_DECIMALES, rounding=ROUND_HALF_UP)


class PruebaRectaCasoImpar(SimpleTestCase):
    """CP-01: recta del Caso 1 (5 periodos)."""

    def setUp(self):
        self.recta = calcular_recta(CASO_1_SERIE)

    def test_sumatorias(self):
        self.assertEqual(self.recta.n, 5)
        self.assertEqual(self.recta.suma_x, Decimal("15"))
        self.assertEqual(self.recta.suma_y, Decimal("5000"))
        self.assertEqual(self.recta.suma_x2, Decimal("55"))
        self.assertEqual(self.recta.suma_xy, Decimal("15800"))

    def test_pendiente_e_intercepto(self):
        self.assertEqual(self.recta.b, Decimal("80"))
        self.assertEqual(self.recta.a, Decimal("760"))

    def test_coeficientes_son_decimal(self):
        self.assertIsInstance(self.recta.a, Decimal)
        self.assertIsInstance(self.recta.b, Decimal)


class PruebaRectaCasoPar(SimpleTestCase):
    """CP-02: recta del Caso 2 (6 periodos)."""

    def setUp(self):
        self.recta = calcular_recta(CASO_2_SERIE)

    def test_sumatorias(self):
        self.assertEqual(self.recta.n, 6)
        self.assertEqual(self.recta.suma_x, Decimal("21"))
        self.assertEqual(self.recta.suma_y, Decimal("1474"))
        self.assertEqual(self.recta.suma_x2, Decimal("91"))
        self.assertEqual(self.recta.suma_xy, Decimal("5410"))

    def test_pendiente_e_intercepto_con_cuatro_decimales(self):
        self.assertEqual(a_cuatro_decimales(self.recta.b), Decimal("14.3429"))
        self.assertEqual(a_cuatro_decimales(self.recta.a), Decimal("195.4667"))

    def test_coeficientes_sin_redondear(self):
        # La sección 5 pide calcular con todos los decimales y mostrar con 4.
        self.assertNotEqual(self.recta.b, Decimal("14.3429"))
        self.assertNotEqual(self.recta.a, Decimal("195.4667"))
        self.assertIsInstance(self.recta.a, Decimal)
        self.assertIsInstance(self.recta.b, Decimal)


class PruebaHistorialInsuficiente(SimpleTestCase):
    """CP-04: con menos de 5 periodos se bloquea el cálculo."""

    def test_minimo_de_periodos(self):
        self.assertEqual(MINIMO_PERIODOS, 5)

    def test_cuatro_periodos_bloquean_con_motivo(self):
        with self.assertRaises(HistorialInvalido) as contexto:
            calcular_recta(CP_04_SERIE)
        self.assertTrue(str(contexto.exception).strip())


class PruebaValidarHistorial(SimpleTestCase):
    """Paso 1: X consecutiva desde 1, sin huecos y con n >= 5."""

    def test_periodos_consecutivos_desde_uno(self):
        validar_historial([1, 2, 3, 4, 5])

    def test_rechaza_hueco(self):
        with self.assertRaises(HistorialInvalido):
            validar_historial([1, 2, 4, 5, 6])

    def test_rechaza_si_no_empieza_en_uno(self):
        with self.assertRaises(HistorialInvalido):
            validar_historial([2, 3, 4, 5, 6])

    def test_rechaza_menos_de_cinco(self):
        with self.assertRaises(HistorialInvalido):
            validar_historial([1, 2, 3, 4])


class PruebaHistorialConstante(SimpleTestCase):
    """CP-14: con ventas iguales, b = 0 y a = el valor constante."""

    def test_pendiente_cero(self):
        recta = calcular_recta(CP_14_SERIE)
        self.assertEqual(recta.b, Decimal("0"))
        self.assertEqual(recta.a, Decimal("100"))
        self.assertEqual(recta.suma_y, Decimal("500"))


class PruebaSerieTotal(SimpleTestCase):
    """Criterio 4: Y es el total de todas las líneas de la empresa."""

    def test_suma_productos_y_categoria_sin_productos(self):
        serie = serie_total([CASO_2_JUGO, CASO_2_AGUA, CASO_2_SNACKS])
        self.assertEqual(list(serie), CASO_2_SERIE)

    def test_recta_con_la_serie_total(self):
        recta = calcular_recta(serie_total([CASO_2_JUGO, CASO_2_AGUA, CASO_2_SNACKS]))
        self.assertEqual(recta.n, 6)
        self.assertEqual(recta.suma_y, Decimal("1474"))
        self.assertEqual(recta.suma_xy, Decimal("5410"))


# Pruebas agregadas por TI-08.1 (interpretación y entradas inválidas).


class PruebaInterpretarRecta(SimpleTestCase):
    """Paso 4: texto de la interpretación, con b a 4 decimales."""

    def test_pendiente_positiva(self):
        from calculos.servicios import interpretar_recta

        self.assertEqual(
            interpretar_recta(Decimal("80")),
            "Cada periodo se venden en promedio 80,0000 unidades más.",
        )

    def test_pendiente_del_caso_par(self):
        from calculos.servicios import interpretar_recta

        self.assertEqual(
            interpretar_recta(Decimal(1506) / Decimal(105)),
            "Cada periodo se venden en promedio 14,3429 unidades más.",
        )

    def test_pendiente_negativa(self):
        from calculos.servicios import interpretar_recta

        # Datos de CP-05 (500, 400, 300, 200, 100): b = -100.
        recta = calcular_recta([500, 400, 300, 200, 100])
        self.assertEqual(recta.b, Decimal("-100"))
        self.assertEqual(
            interpretar_recta(recta.b),
            "Cada periodo se venden en promedio 100,0000 unidades menos.",
        )


class PruebaEntradasInvalidas(SimpleTestCase):
    """Controles de entrada: líneas desparejas y float."""

    def test_lineas_con_distintos_periodos(self):
        with self.assertRaises(HistorialInvalido):
            serie_total([[1, 2, 3, 4, 5], [1, 2, 3, 4]])

    def test_rechaza_float(self):
        with self.assertRaises(TypeError):
            calcular_recta([850.0, 920, 980, 1080, 1170])
