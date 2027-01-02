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


# Pruebas de la confiabilidad (HU-11, TI-11.1). Paso 5 de la sección 5.

# CP-06: confiabilidad Media y Baja.
CP_06_MEDIA = [100, 115, 110, 130, 135]
CP_06_BAJA = [200, 230, 210, 250, 240]

SEIS_DECIMALES = Decimal("0.000001")
OCHO_DECIMALES = Decimal("0.00000001")


def _r2_de(serie):
    """El ResultadoR2 de una serie, con la a y la b sin redondear de su recta."""
    recta = calcular_recta(serie)
    return _servicios().calcular_r2(serie, recta.a, recta.b)


class PruebaValoresTendencia(SimpleTestCase):
    """CP-31: lo que marca la recta en cada periodo vendido."""

    CP_31 = (
        (CASO_1_SERIE, [840, 920, 1000, 1080, 1160], -20),
        (CASO_2_SERIE, [210, 224, 238, 253, 267, 282], -10),
    )

    def enteros(self, a, b, n):
        s = _servicios()
        return [s.redondear_unidades(valor) for valor in s.valores_tendencia(a, b, n)]

    def test_cp_31_en_enteros(self):
        for serie, esperados, _ in self.CP_31:
            with self.subTest(serie=serie):
                recta = calcular_recta(serie)
                self.assertEqual(self.enteros(recta.a, recta.b, recta.n), esperados)

    def test_cp_31_el_que_mas_se_aleja_es_el_tercero(self):
        for serie, _, diferencia in self.CP_31:
            with self.subTest(serie=serie):
                recta = calcular_recta(serie)
                tendencia = self.enteros(recta.a, recta.b, recta.n)
                diferencias = [y - valor for y, valor in zip(serie, tendencia)]
                self.assertEqual(max(diferencias, key=abs), diferencia)
                self.assertEqual(diferencias.index(diferencia), 2)

    def test_van_sin_redondear(self):
        recta = calcular_recta(CASO_2_SERIE)
        valores = _servicios().valores_tendencia(recta.a, recta.b, recta.n)
        self.assertEqual(valores[0], recta.a + recta.b)
        self.assertEqual(valores[5], recta.a + recta.b * 6)
        self.assertNotEqual(valores[0], 210)

    def test_con_la_a_y_la_b_guardadas(self):
        """La API parte de los 8 decimales guardados (decisión 9): mismos enteros."""
        for serie, esperados, _ in self.CP_31:
            with self.subTest(serie=serie):
                recta = calcular_recta(serie)
                a, b = (
                    valor.quantize(OCHO_DECIMALES, rounding=ROUND_HALF_UP)
                    for valor in (recta.a, recta.b)
                )
                self.assertEqual(self.enteros(a, b, recta.n), esperados)

    def test_con_el_horizonte_da_la_recta_completa(self):
        """Con n + 3 termina en los valores de CP-03: es la recta que dibuja HU-10."""
        for serie, proyectado in (
            (CASO_1_SERIE, [1240, 1320, 1400]), (CASO_2_SERIE, [296, 310, 325]),
        ):
            with self.subTest(serie=serie):
                recta = calcular_recta(serie)
                enteros = self.enteros(recta.a, recta.b, recta.n + 3)
                self.assertEqual(len(enteros), len(serie) + 3)
                self.assertEqual(enteros[-3:], proyectado)


class PruebaRedondearUnidades(SimpleTestCase):
    """Paso 6: redondeo aritmético a entero, el mismo de proyectar."""

    def test_redondeo(self):
        for valor, esperado in (("0.5", 1), ("2.4999", 2), ("2.5", 3), ("-2.5", -3), ("0", 0)):
            with self.subTest(valor=valor):
                self.assertEqual(_servicios().redondear_unidades(Decimal(valor)), esperado)

    def test_devuelve_un_entero(self):
        self.assertIsInstance(_servicios().redondear_unidades(Decimal("1240.2")), int)

    def test_un_5_exacto_sube_aunque_decimal_lo_deje_por_debajo(self):
        """F-A14: el noveno periodo es 92,5, pero a + b·9 da 92,4999...96."""
        recta = calcular_recta([100, 100, 100, 100, 95, 95, 95])
        self.assertLess(recta.a + recta.b * 9, Decimal("92.5"))
        noveno = _servicios().proyectar(recta.a, recta.b, recta.n, 3)[1]
        self.assertEqual((noveno.numero, noveno.unidades), (9, 93))

    def test_cerca_de_5_sin_llegar_no_sube(self):
        """El valor más cercano a 92,5 que no debe subir: tiene 15 decimales."""
        self.assertEqual(_servicios().redondear_unidades(Decimal("92.499999999999999")), 92)


class PruebaCalcularR2(SimpleTestCase):
    """Criterios 1, 2 y 3: CP-01, CP-02, CP-06 y CP-14, y el caso b = 0."""

    def comprobar(self, serie, r2, nivel):
        """r2 con los 6 decimales que se guardan. Devuelve el resultado."""
        resultado = _r2_de(serie)
        self.assertEqual(
            resultado.r2.quantize(SEIS_DECIMALES, rounding=ROUND_HALF_UP), Decimal(r2)
        )
        self.assertEqual(resultado.confiabilidad, nivel)
        return resultado

    def test_cp_01_caso_impar(self):
        resultado = self.comprobar(CASO_1_SERIE, "0.990712", "ALTA")
        self.assertEqual(a_cuatro_decimales(resultado.r2), Decimal("0.9907"))
        self.assertEqual((resultado.suma_residuos, resultado.suma_total), (600, 64600))

    def test_cp_02_caso_par(self):
        resultado = self.comprobar(CASO_2_SERIE, "0.958142", "ALTA")
        self.assertEqual(a_cuatro_decimales(resultado.r2), Decimal("0.9581"))
        self.assertEqual(
            [a_cuatro_decimales(suma) for suma in (resultado.suma_residuos, resultado.suma_total)],
            [Decimal("157.2762"), Decimal("3757.3333")],
        )

    def test_cp_06_media_y_baja(self):
        media = self.comprobar(CP_06_MEDIA, "0.870482", "MEDIA")
        self.assertEqual(a_cuatro_decimales(media.r2), Decimal("0.8705"))
        baja = self.comprobar(CP_06_BAJA, "0.581395", "BAJA")
        self.assertEqual(a_cuatro_decimales(baja.r2), Decimal("0.5814"))

    def test_cp_14_no_aplica(self):
        resultado = _r2_de(CP_14_SERIE)
        self.assertIsNone(resultado.r2)
        self.assertEqual(resultado.confiabilidad, "NO_APLICA")
        self.assertEqual((resultado.suma_residuos, resultado.suma_total), (0, 0))

    def test_pendiente_cero_con_ventas_que_varian(self):
        """b = 0 no es "no aplica": la recta no explica nada, R² = 0 y Baja."""
        # En la segunda, el promedio (22/7) no es exacto.
        for serie in ([100, 110, 100, 110, 100], [1, 2, 5, 6, 5, 2, 1]):
            with self.subTest(serie=serie):
                self.assertEqual(calcular_recta(serie).b, 0)
                resultado = _r2_de(serie)
                self.assertEqual(resultado.r2, 0)
                # Un cero con signo se vería como "-0,0000".
                self.assertFalse(resultado.r2.is_signed())
                self.assertEqual(resultado.confiabilidad, "BAJA")

    def test_ventas_en_linea_recta(self):
        for serie in ([100, 200, 300, 400, 500], [500, 400, 300, 200, 100]):
            with self.subTest(serie=serie):
                resultado = _r2_de(serie)
                self.assertEqual((resultado.r2, resultado.confiabilidad), (1, "ALTA"))

    def test_r2_va_sin_redondear(self):
        r2 = _r2_de(CASO_1_SERIE).r2
        self.assertEqual(r2, 1 - Decimal(600) / Decimal(64600))
        self.assertNotEqual(r2, r2.quantize(SEIS_DECIMALES, rounding=ROUND_HALF_UP))


class PruebaClasificarConfiabilidad(SimpleTestCase):
    """Criterio 3: Alta desde 0,90; Media desde 0,70; Baja si es menor."""

    def test_limites(self):
        for r2, nivel in (
            ("1", "ALTA"), ("0.90", "ALTA"), ("0.8999", "MEDIA"),
            ("0.70", "MEDIA"), ("0.6999", "BAJA"), ("0", "BAJA"),
        ):
            with self.subTest(r2=r2):
                self.assertEqual(_servicios().clasificar_confiabilidad(Decimal(r2)), nivel)

    def test_clasifica_sin_redondear_a_cuatro_decimales(self):
        """0,89996 y 0,69996 se ven como 0,9000 y 0,7000, pero no llegan al límite."""
        for r2, nivel in (("0.89996", "MEDIA"), ("0.69996", "BAJA")):
            with self.subTest(r2=r2):
                self.assertEqual(_servicios().clasificar_confiabilidad(Decimal(r2)), nivel)

    def test_sin_r2_no_aplica(self):
        self.assertEqual(_servicios().clasificar_confiabilidad(None), "NO_APLICA")

    def test_r2_exacto_en_el_limite(self):
        """Regla de HU-11: un R² de 0,90 es Alta aunque Decimal lo deje en 0,8999…9."""
        en_noventa = _r2_de([8, 9, 7, 5, 1, 0, 0])
        self.assertLess(en_noventa.r2, Decimal("0.90"))
        self.assertEqual(en_noventa.confiabilidad, "ALTA")
        self.assertEqual(_r2_de([0, 2, 4, 2, 7]).confiabilidad, "MEDIA")
        # El mismo error de la última cifra, en el límite de Media.
        casi_setenta = Decimal("0.70") - Decimal("1E-28")
        self.assertEqual(_servicios().clasificar_confiabilidad(casi_setenta), "MEDIA")


class PruebaConfiabilidadEntradas(SimpleTestCase):
    """Regla 3.3: el cálculo no acepta float."""

    def test_rechaza_float(self):
        s = _servicios()
        a, b = Decimal("760"), Decimal("80")
        for nombre, llamada in (
            ("valores_tendencia", lambda: s.valores_tendencia(760.0, b, 5)),
            ("redondear_unidades", lambda: s.redondear_unidades(0.5)),
            ("calcular_r2, ventas", lambda: s.calcular_r2([850.0, 920, 980, 1080, 1170], a, b)),
            ("calcular_r2, pendiente", lambda: s.calcular_r2(CASO_1_SERIE, a, 80.0)),
            ("clasificar_confiabilidad", lambda: s.clasificar_confiabilidad(0.95)),
        ):
            with self.subTest(funcion=nombre), self.assertRaises(TypeError):
                llamada()


# Pruebas de la participación (HU-12, TI-12.1). Paso 7 de la sección 5.


def _participacion():
    """Importa aquí para no tocar la línea de imports de HU-08."""
    from calculos import servicios

    return servicios


class PruebaParticipacionCalculada(SimpleTestCase):
    """Criterio 1, CP-07 y CP-15 a CP-17: unidades de la línea ÷ unidades del grupo."""

    def partes(self, unidades):
        """La participación como texto, para comprobar también los 4 decimales."""
        return [str(parte) for parte in _participacion().calcular_participacion(unidades)]

    def test_criterio_1(self):
        s = _participacion()
        self.assertEqual(
            s.calcular_participacion([450, 350, 200]),
            [Decimal("0.4500"), Decimal("0.3500"), Decimal("0.2000")],
        )

    def test_cp_07_categorias(self):
        s = _participacion()
        bebidas = sum(CASO_2_JUGO) + sum(CASO_2_AGUA)
        snacks = sum(CASO_2_SNACKS)
        self.assertEqual((bebidas, snacks), (885, 589))
        self.assertEqual(
            s.calcular_participacion([bebidas, snacks]),
            [Decimal("0.6004"), Decimal("0.3996")],
        )

    def test_cp_07_productos_de_bebidas(self):
        s = _participacion()
        self.assertEqual(
            s.calcular_participacion([sum(CASO_2_JUGO), sum(CASO_2_AGUA)]),
            [Decimal("0.6655"), Decimal("0.3345")],
        )

    def test_la_ultima_recibe_el_remanente(self):
        s = _participacion()
        resultado = s.calcular_participacion([1, 1, 1])
        self.assertEqual(
            resultado, [Decimal("0.3333"), Decimal("0.3333"), Decimal("0.3334")]
        )
        self.assertEqual(sum(resultado), Decimal("1"))

    def test_una_sola_linea(self):
        s = _participacion()
        self.assertEqual(s.calcular_participacion([589]), [Decimal("1.0000")])

    # HU-33 (TI-33.2): líneas y grupos sin ventas.

    def test_cp_15_linea_sin_ventas(self):
        self.assertEqual(self.partes([100, 100, 0]), ["0.5000", "0.5000", "0.0000"])

    def test_cp_16_la_ultima_linea_no_vendio(self):
        self.assertEqual(
            self.partes([1, 1, 4, 0]), ["0.1667", "0.1667", "0.6666", "0.0000"]
        )

    def test_cp_17_grupo_sin_ventas(self):
        self.assertEqual(self.partes([0, 0]), ["0.0000", "0.0000"])

    def test_el_remanente_va_a_la_ultima_linea_con_ventas(self):
        casos = [
            ([1, 1, 1, 0], ["0.3333", "0.3333", "0.3334", "0.0000"]),
            ([1, 1, 1, 1, 1, 1, 0], ["0.1667"] * 5 + ["0.1665", "0.0000"]),
            ([7, 0, 0], ["1.0000", "0.0000", "0.0000"]),
            ([1, 0, 1], ["0.5000", "0.0000", "0.5000"]),
        ]
        for unidades, esperado in casos:
            with self.subTest(unidades=unidades):
                self.assertEqual(self.partes(unidades), esperado)

    def test_redondeo_aritmetico(self):
        # 1 ÷ 32 = 0,03125: el 5 sube, igual que en Excel.
        self.assertEqual(self.partes([1, 31]), ["0.0313", "0.9687"])


class PruebaUltimaConVentas(SimpleTestCase):
    """HU-33: qué línea recibe el remanente, para el cálculo y para la pantalla."""

    def test_posicion_de_la_ultima_linea_con_ventas(self):
        s = _participacion()
        casos = [([5, 3], 1), ([5, 3, 0], 1), ([7, 0, 0], 0), ([0, 0], None), ([], None)]
        for unidades, esperada in casos:
            with self.subTest(unidades=unidades):
                self.assertEqual(s.ultima_con_ventas(unidades), esperada)


class PruebaParticipacionInvalida(SimpleTestCase):
    """Casos en que la participación calculada no se puede obtener."""

    def test_ultima_linea_negativa_por_redondeo(self):
        # Todas venden: seis líneas de 10 000 dan 0,1667 cada una, suman 1,0002
        # y la última, que vendió 1, quedaría en -0,0002.
        s = _participacion()
        with self.assertRaises(s.ParticipacionInvalida) as contexto:
            s.calcular_participacion([10000] * 6 + [1])
        self.assertIn("use la participación manual", str(contexto.exception))

    def test_rechaza_float(self):
        s = _participacion()
        with self.assertRaises(TypeError):
            s.calcular_participacion([450.0, 350, 200])


class PruebaParticipacionManual(SimpleTestCase):
    """CP-08: los porcentajes manuales de un grupo deben sumar 100 %."""

    def test_cp_08_no_suma_cien(self):
        s = _participacion()
        with self.assertRaises(s.ParticipacionInvalida) as contexto:
            s.validar_participacion_manual(
                [Decimal("0.45"), Decimal("0.35"), Decimal("0.15")]
            )
        self.assertIn("100 %", str(contexto.exception))

    def test_suma_cien(self):
        s = _participacion()
        s.validar_participacion_manual(
            [Decimal("0.45"), Decimal("0.35"), Decimal("0.20")]
        )


# Pruebas de la proyección (HU-09, TI-09.1). Paso 6 de la sección 5.


def _servicios():
    """Importa aquí para no tocar la línea de imports de HU-08."""
    from calculos import servicios

    return servicios


def _unidades(valores):
    return [valor.unidades for valor in valores]


class PruebaProyeccionCasos(SimpleTestCase):
    """CP-03 y CP-14, con a y b sin redondear tal como los da calcular_recta."""

    def test_cp_03_caso_impar(self):
        s = _servicios()
        recta = calcular_recta(CASO_1_SERIE)
        valores = s.proyectar(recta.a, recta.b, recta.n, 3)
        self.assertEqual([v.numero for v in valores], [6, 7, 8])
        self.assertEqual(_unidades(valores), [1240, 1320, 1400])

    def test_cp_03_caso_par(self):
        s = _servicios()
        recta = calcular_recta(CASO_2_SERIE)
        self.assertEqual(_unidades(s.proyectar(recta.a, recta.b, recta.n, 3)), [296, 310, 325])
        valores = s.proyectar(recta.a, recta.b, recta.n, 4)
        self.assertEqual([v.numero for v in valores], [7, 8, 9, 10])
        self.assertEqual(_unidades(valores), [296, 310, 325, 339])

    def test_cp_14_historial_constante(self):
        s = _servicios()
        recta = calcular_recta(CP_14_SERIE)
        self.assertEqual(_unidades(s.proyectar(recta.a, recta.b, recta.n, 3)), [100, 100, 100])

    def test_etiqueta(self):
        s = _servicios()
        valores = s.proyectar(Decimal("760"), Decimal("80"), 5, 1)
        self.assertEqual(valores[0].etiqueta, "Periodo 6")

    def test_con_los_nombres_del_historial(self):
        """CP-35: solo cambian los nombres; las unidades son las de CP-03."""
        s = _servicios()
        recta = calcular_recta(CASO_1_SERIE)
        valores = s.proyectar(recta.a, recta.b, recta.n, 3, MESES[:5])
        self.assertEqual(
            [(v.numero, v.etiqueta, v.unidades) for v in valores],
            [(6, "Junio", 1240), (7, "Julio", 1320), (8, "Agosto", 1400)],
        )


class PruebaProyeccionNegativa(SimpleTestCase):
    """CP-05: 0 es válido; los negativos tienen advertencia y no se reemplazan por 0."""

    def setUp(self):
        s = _servicios()
        self.s = s
        recta = calcular_recta([500, 400, 300, 200, 100])
        self.valores = s.proyectar(recta.a, recta.b, recta.n, 3)

    def test_valores(self):
        self.assertEqual(_unidades(self.valores), [0, -100, -200])

    def test_no_es_valida(self):
        self.assertFalse(self.s.proyeccion_valida(self.valores))

    def test_advertencias_solo_en_negativos(self):
        advertencias = self.s.advertencias_proyeccion(self.valores)
        self.assertEqual(len(advertencias), 2)
        self.assertIn("X = 7", advertencias[0])
        self.assertIn("X = 8", advertencias[1])
        self.assertFalse(any("X = 6" in texto for texto in advertencias))

    def test_cero_es_valido(self):
        self.assertTrue(self.s.proyeccion_valida(self.valores[:1]))


class PruebaRedondeoProyeccion(SimpleTestCase):
    """Criterio 3: redondeo aritmético (0,5 sube), igual que Excel."""

    def test_medio_sube(self):
        s = _servicios()
        self.assertEqual(_unidades(s.proyectar(Decimal("0.5"), Decimal("1"), 1, 1)), [3])

    def test_usa_a_y_b_sin_redondear(self):
        s = _servicios()
        recta = calcular_recta(CASO_2_SERIE)
        self.assertEqual(_unidades(s.proyectar(recta.a, recta.b, recta.n, 1)), [296])


class PruebaHorizonte(SimpleTestCase):
    """Criterio 4: de 1 a 12 periodos, con aviso de incertidumbre."""

    def test_constantes(self):
        s = _servicios()
        self.assertEqual(
            (s.HORIZONTE_MINIMO, s.HORIZONTE_MAXIMO, s.HORIZONTE_POR_DEFECTO), (1, 12, 3)
        )
        self.assertTrue(s.AVISO_INCERTIDUMBRE.strip())

    def test_limites_validos(self):
        s = _servicios()
        self.assertEqual(len(s.proyectar(Decimal("760"), Decimal("80"), 5, 1)), 1)
        self.assertEqual(len(s.proyectar(Decimal("760"), Decimal("80"), 5, 12)), 12)

    def test_fuera_de_rango(self):
        s = _servicios()
        for h in (0, 13, 3.0):
            with self.subTest(h=h), self.assertRaises(s.HorizonteInvalido):
                s.proyectar(Decimal("760"), Decimal("80"), 5, h)


# Nombres de los periodos proyectados (HU-11, TI-11.3). Paso 6 de la sección 5.

MESES = [
    "Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio",
    "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre",
]


class PruebaEtiquetasSiguientes(SimpleTestCase):
    """CP-35 y las decisiones 2 y 3 de HU-11. Deciden los dos últimos nombres del historial."""

    def comprobar(self, casos):
        """casos: los dos últimos nombres de un historial de 5 periodos, y los que siguen."""
        for ultimos, esperados in casos:
            with self.subTest(ultimos=ultimos):
                historial = ["Uno", "Dos", "Tres", *ultimos]
                self.assertEqual(
                    _servicios().etiquetas_siguientes(historial, 5, len(esperados)), esperados
                )

    def comprobar_no_sigue(self, *casos):
        self.comprobar([(ultimos, ["Periodo 6", "Periodo 7"]) for ultimos in casos])

    def test_cp_35(self):
        casos = (
            (MESES[:5], ["Junio", "Julio", "Agosto"]),
            (["T1", "T2", "T3", "T4", "T5", "T6"], ["T7", "T8"]),
            ([f"Periodo {numero}" for numero in range(1, 6)], ["Periodo 6"]),
            ([f"{mes} 2026" for mes in MESES[7:]], ["Enero 2027"]),
            (["Verano", "Carnaval", "Aniversario", "Feria", "Rebajas"], ["Periodo 6"]),
        )
        for historial, esperados in casos:
            with self.subTest(historial=historial):
                obtenidos = _servicios().etiquetas_siguientes(
                    historial, len(historial), len(esperados)
                )
                self.assertEqual(obtenidos, esperados)

    def test_sigue_el_numero_de_la_empresa_y_no_el_del_sistema(self):
        self.comprobar([(["Periodo 10", "Periodo 11"], ["Periodo 12", "Periodo 13"])])

    def test_los_doce_meses(self):
        """Completos y de tres letras, solos y con año, también de diciembre a enero."""
        for nombres in (MESES, [mes[:3] for mes in MESES]):
            solos = nombres * 2
            con_anio = [f"{mes} {anio}" for anio in (2026, 2027) for mes in nombres]
            for serie in (solos, con_anio):
                self.comprobar([(serie[i:i + 2], serie[i + 2:i + 5]) for i in range(12)])

    def test_doce_periodos(self):
        self.comprobar([(["Abril", "Mayo"], MESES[5:] + MESES[:5])])

    def test_conserva_los_ceros(self):
        self.comprobar([
            (["T05", "T06"], ["T07", "T08"]),
            (["T08", "T09"], ["T10", "T11"]),
            (["T9", "T10"], ["T11"]),
            (["01", "02"], ["03"]),
            (["98", "99"], ["100"]),
        ])

    def test_conserva_las_mayusculas(self):
        self.comprobar([
            (["ABRIL", "MAYO"], ["JUNIO"]),
            (["abril", "mayo"], ["junio"]),
            (["NOV 2026", "DIC 2026"], ["ENE 2027"]),
            # Al comparar no importan: el nombre nuevo se escribe como el último.
            (["abril", "Mayo"], ["Junio"]),
            (["t5", "T6"], ["T7"]),
        ])

    def test_anios(self):
        self.comprobar([
            (["2025", "2026"], ["2027", "2028"]),
            (["Año 2025", "Año 2026"], ["Año 2027"]),
            (["Diciembre 2025", "Enero 2026"], ["Febrero 2026"]),
            # Una empresa que solo registra noviembres.
            (["Noviembre de 2025", "Noviembre de 2026"], ["Noviembre de 2027"]),
        ])

    def test_con_otro_numero_ademas_del_final_no_sigue(self):
        """Sin esta regla, después de 2026-12 seguiría 2026-13, que no existe."""
        self.comprobar_no_sigue(
            ["2026-11", "2026-12"], ["Semana 51 2025", "Semana 52 2025"],
            ["26-11", "26-12"], ["Año 1 T3", "Año 1 T4"], ["Local 2 T5", "Local 2 T6"],
        )

    def test_trimestres_con_anio(self):
        """F-A25: después del cuarto trimestre empieza otro año."""
        for texto in ("T", "Q", "Trimestre "):
            serie = [f"{texto}{numero} {anio}" for anio in (2025, 2026, 2027) for numero in range(1, 5)]
            self.comprobar([(serie[i:i + 2], serie[i + 2:i + 7]) for i in range(4)])

    def test_trimestres_con_anio_conservan_como_se_escribieron(self):
        self.comprobar([
            (["t3 2025", "t4 2025"], ["t1 2026"]),
            (["q3 2025", "q4 2025"], ["q1 2026"]),
            (["TRIMESTRE 3 2025", "TRIMESTRE 4 2025"], ["TRIMESTRE 1 2026"]),
            (["trimestre 3 2025", "trimestre 4 2025"], ["trimestre 1 2026"]),
            (["T 3 2025", "T 4 2025"], ["T 1 2026"]),
            (["T3  2025", "T4  2025"], ["T1  2026"]),
            (["t3 2025", "T4 2025"], ["T1 2026"]),
        ])

    def test_trimestres_sin_anio_siguen_contando(self):
        """CP-35: sin año no se sabe que T4 es el último."""
        self.comprobar([
            (["T3", "T4"], ["T5", "T6"]),
            (["Q3", "Q4"], ["Q5"]),
            (["Trimestre 3", "Trimestre 4"], ["Trimestre 5"]),
        ])

    def test_trimestres_que_no_se_reconocen(self):
        self.comprobar_no_sigue(
            ["T4 2025", "T5 2025"], ["T5 2025", "T6 2025"], ["T0 2025", "T1 2025"],
            ["T03 2025", "T04 2025"], ["T3 25", "T4 25"], ["T3-2025", "T4-2025"],
            ["T3 de 2025", "T4 de 2025"], ["S3 2025", "S4 2025"],
            # Son trimestres, pero el último no sigue al penúltimo.
            ["T4 2025", "T4 2026"], ["T4 2025", "T1 2025"], ["T2 2025", "T4 2025"],
        )

    def test_trimestres_hasta_el_anio_9999(self):
        """Un año de cinco cifras ya no se reconoce: no falla y queda "Periodo"."""
        self.comprobar_no_sigue(["T3 9999", "T4 9999"])

    def test_otra_forma_no_sigue(self):
        self.comprobar_no_sigue(
            ["Oct-26", "Nov-26"], ["Octubre de 2026", "Noviembre de 2026"],
            ["Ene.", "Feb."], ["1T", "2T"],
        )

    def test_si_el_ultimo_no_sigue_al_penultimo_no_continua(self):
        self.comprobar_no_sigue(
            ["Abril", "Junio"], ["Mayo", "Abril"], ["T5", "T5"], ["Semana 4", "Mes 5"],
            ["Abr", "Mayo"], ["T05", "T6"], ["Abril 2025", "Mayo 2026"], ["Feria", "T6"],
        )

    def test_sin_nombres(self):
        for etiquetas in (None, [], ["Mayo"]):
            with self.subTest(etiquetas=etiquetas):
                self.assertEqual(
                    _servicios().etiquetas_siguientes(etiquetas, 5, 2), ["Periodo 6", "Periodo 7"]
                )

    def test_60_caracteres(self):
        """El que termina en 9 entra justo; el que termina en 10 tendría 61."""
        texto = "T" * 59
        self.comprobar([([f"{texto}7", f"{texto}8"], [f"{texto}9", "Periodo 7"])])


# Pruebas de la distribución (HU-13, TI-13.1). Paso 8 de la sección 5.


def _linea(nombre, participacion, vendidas=0, productos=()):
    """LineaReparto a partir de textos, para que las pruebas se lean fácil."""
    return _servicios().LineaReparto(
        nombre=nombre,
        participacion=Decimal(participacion),
        unidades_vendidas=vendidas,
        productos=list(productos),
    )


def _caso_1():
    """Caso 1 (sección 6.1): tres categorías con participación manual."""
    return [_linea("Damas", "0.45"), _linea("Caballeros", "0.35"), _linea("Niños", "0.20")]


def _caso_2():
    """Caso 2 (sección 6.2): dos niveles con participación calculada (CP-07)."""
    jugo, agua, snacks = sum(CASO_2_JUGO), sum(CASO_2_AGUA), sum(CASO_2_SNACKS)
    return [
        _linea(
            "Bebidas",
            "0.6004",
            jugo + agua,
            [_linea("Jugo", "0.6655", jugo), _linea("Agua", "0.3345", agua)],
        ),
        _linea("Snacks", "0.3996", snacks),
    ]


def _caso_3():
    """Caso 3 (sección 6.3): cuatro categorías con participación manual."""
    return [_linea("A", "0.40"), _linea("B", "0.30"), _linea("C", "0.20"), _linea("D", "0.10")]


CASO_1_PROYECTADO = [1240, 1320, 1400]
CASOS_2_Y_3_PROYECTADO = [296, 310, 325, 339]


class PruebaDistribucionManual(SimpleTestCase):
    """CP-09 (Caso 1) y CP-18 (Caso 3): la última con porcentaje recibe el remanente."""

    def test_cp_09_caso_1(self):
        s = _servicios()
        esperado = {1240: [558, 434, 248], 1320: [594, 462, 264], 1400: [630, 490, 280]}
        for unidades, lineas in esperado.items():
            with self.subTest(unidades=unidades):
                self.assertEqual(
                    s.distribuir(unidades, _caso_1(), False),
                    [(valor, []) for valor in lineas],
                )

    def test_cp_18_caso_3(self):
        s = _servicios()
        esperado = {
            296: [118, 89, 59, 30],
            310: [124, 93, 62, 31],
            325: [130, 98, 65, 32],
            339: [136, 102, 68, 33],
        }
        for unidades, lineas in esperado.items():
            with self.subTest(unidades=unidades):
                self.assertEqual(
                    s.distribuir(unidades, _caso_3(), False),
                    [(valor, []) for valor in lineas],
                )

    def test_categoria_con_cero_por_ciento(self):
        # Tiene ventas en el historial, pero en modo manual manda el porcentaje.
        s = _servicios()
        productos = [_linea("P1", "0.5", 10), _linea("P2", "0.5", 10)]
        categorias = [_linea("A", "0", 20, productos), _linea("B", "1")]
        self.assertEqual(s.distribuir(10, categorias, False), [(0, [0, 0]), (10, [])])


class PruebaDistribucionManualConCero(SimpleTestCase):
    """CP-10 b): en modo manual, las líneas con 0 % reciben 0 y no entran en el reparto."""

    # (unidades, porcentajes, reparto esperado)
    CASOS = [
        (3, ["0.5", "0.5", "0"], [2, 1, 0]),
        (301, ["0.5", "0.5", "0"], [151, 150, 0]),
        (3, ["0", "0.5", "0.5"], [0, 2, 1]),
        (3, ["0.5", "0", "0.5"], [2, 0, 1]),
        (3, ["0.5", "0.5", "0", "0"], [2, 1, 0, 0]),
    ]

    def lineas(self, porcentajes):
        # Con ventas en el historial: en modo manual manda el porcentaje.
        return [_linea(f"L{i}", valor, 10) for i, valor in enumerate(porcentajes)]

    def test_entre_categorias(self):
        s = _servicios()
        for unidades, porcentajes, esperado in self.CASOS:
            with self.subTest(unidades=unidades, porcentajes=porcentajes):
                self.assertEqual(
                    s.distribuir(unidades, self.lineas(porcentajes), False),
                    [(valor, []) for valor in esperado],
                )

    def test_entre_los_productos_de_una_categoria(self):
        s = _servicios()
        for unidades, porcentajes, esperado in self.CASOS:
            with self.subTest(unidades=unidades, porcentajes=porcentajes):
                categorias = [_linea("A", "1", 10, self.lineas(porcentajes))]
                self.assertEqual(
                    s.distribuir(unidades, categorias, False), [(unidades, esperado)]
                )

    def test_ultima_categoria_con_cero_y_productos(self):
        s = _servicios()
        productos = [_linea("P1", "0.5", 10), _linea("P2", "0.5", 10)]
        categorias = [_linea("A", "0.5"), _linea("B", "0.5"), _linea("C", "0", 20, productos)]
        self.assertEqual(
            s.distribuir(301, categorias, False), [(151, []), (150, []), (0, [0, 0])]
        )


class PruebaDistribucionCalculada(SimpleTestCase):
    """CP-09 (Caso 2, dos niveles) y CP-15 (líneas sin ventas)."""

    def test_cp_09_caso_2(self):
        s = _servicios()
        esperado = {
            296: [(178, [118, 60]), (118, [])],
            310: [(186, [124, 62]), (124, [])],
            325: [(195, [130, 65]), (130, [])],
            339: [(204, [136, 68]), (135, [])],
        }
        for unidades, lineas in esperado.items():
            with self.subTest(unidades=unidades):
                self.assertEqual(s.distribuir(unidades, _caso_2(), True), lineas)

    def test_cp_15_linea_sin_ventas(self):
        s = _servicios()
        categorias = [_linea("A", "0.5", 100), _linea("B", "0.5", 100), _linea("C", "0", 0)]
        self.assertEqual(s.distribuir(301, categorias, True), [(151, []), (150, []), (0, [])])

    def test_categoria_sin_ventas_con_productos(self):
        s = _servicios()
        productos = [_linea("P1", "0", 0), _linea("P2", "0", 0)]
        categorias = [_linea("A", "1", 50), _linea("B", "0", 0, productos)]
        self.assertEqual(s.distribuir(7, categorias, True), [(7, []), (0, [0, 0])])


class PruebaUltimaLineaConVentas(SimpleTestCase):
    """D-A4: la última línea sale de las unidades vendidas, no de la participación."""

    def test_participacion_cero_por_redondeo_con_ventas(self):
        s = _servicios()
        ventas = [3333, 3333, 3334, 1]
        partes = s.calcular_participacion(ventas)
        self.assertEqual(partes[-1], Decimal("0"))
        categorias = [
            _linea(f"L{i}", parte, vendidas)
            for i, (parte, vendidas) in enumerate(zip(partes, ventas))
        ]
        self.assertEqual(
            s.distribuir(10, categorias, True), [(3, []), (3, []), (3, []), (1, [])]
        )


class PruebaDistribucionSumaTotal(SimpleTestCase):
    """Criterio 3: la suma repartida es igual al total en los dos niveles."""

    def test_casos_1_2_y_3(self):
        s = _servicios()
        casos = [
            ("Caso 1", _caso_1(), False, CASO_1_PROYECTADO),
            ("Caso 2", _caso_2(), True, CASOS_2_Y_3_PROYECTADO),
            ("Caso 3", _caso_3(), False, CASOS_2_Y_3_PROYECTADO),
        ]
        for nombre, categorias, calculada, proyectado in casos:
            for unidades in proyectado:
                with self.subTest(caso=nombre, unidades=unidades):
                    reparto = s.distribuir(unidades, categorias, calculada)
                    self.assertEqual(sum(total for total, _ in reparto), unidades)
                    for total, productos in reparto:
                        if productos:
                            self.assertEqual(sum(productos), total)


class PruebaDistribucionInvalida(SimpleTestCase):
    """CP-10, CP-17 y demás casos en que no se puede repartir."""

    def rechazo(self, unidades, categorias, calculada):
        """Comprueba que se rechaza y devuelve el motivo."""
        s = _servicios()
        with self.assertRaises(s.DistribucionInvalida) as contexto:
            s.distribuir(unidades, categorias, calculada)
        return str(contexto.exception)

    def test_cp_10_remanente_negativo(self):
        # a): cinco líneas al 20 % darían 1, 1, 1, 1 y -1.
        categorias = [_linea(nombre, "0.2") for nombre in "ABCDE"]
        motivo = self.rechazo(3, categorias, False)
        self.assertIn("«E»", motivo)
        self.assertIn("-1", motivo)
        self.assertIn("corrige los porcentajes", motivo)

    def test_remanente_negativo_entre_productos(self):
        productos = [_linea(f"P{i}", "0.2") for i in range(1, 6)]
        motivo = self.rechazo(3, [_linea("A", "1", 0, productos)], False)
        self.assertIn("«A / P5»", motivo)
        self.assertIn("-1", motivo)
        self.assertIn("corrige los porcentajes", motivo)

    def test_remanente_negativo_calculado_recomienda_la_manual(self):
        categorias = [_linea(f"L{i}", "0.2", 3) for i in range(5)]
        motivo = self.rechazo(3, categorias, True)
        self.assertIn("usa la participación manual", motivo)
        self.assertNotIn("corrige", motivo)

    def test_cp_17_empresa_sin_ventas(self):
        categorias = [_linea("A", "0", 0), _linea("B", "0", 0)]
        self.assertIn("no tiene ventas", self.rechazo(100, categorias, True))

    def test_sin_categorias(self):
        for calculada in (True, False):
            with self.subTest(calculada=calculada):
                self.assertIn("categorías", self.rechazo(100, [], calculada))


class PruebaDistribucionEntradas(SimpleTestCase):
    """Tipos de entrada y de salida."""

    def test_cero_unidades(self):
        s = _servicios()
        self.assertEqual(s.distribuir(0, _caso_2(), True), [(0, [0, 0]), (0, [])])

    def test_rechaza_float(self):
        s = _servicios()
        with self.assertRaises(TypeError):
            s.distribuir(1240.0, _caso_1(), False)
        con_float = [s.LineaReparto("A", 0.5, 0), s.LineaReparto("B", 0.5, 0)]
        with self.assertRaises(TypeError):
            s.distribuir(10, con_float, False)

    def test_devuelve_enteros(self):
        s = _servicios()
        for total, productos in s.distribuir(296, _caso_2(), True):
            for valor in [total, *productos]:
                self.assertIs(type(valor), int)

    def test_se_atrapa_como_participacion_invalida(self):
        s = _servicios()
        with self.assertRaises(s.ParticipacionInvalida):
            s.distribuir(3, [], False)


# Ventas brutas (HU-14, TI-14.1): paso 9, CP-11, CP-18, CP-19 y CP-20.
# Unidades por línea de la proyección, tomadas de las secciones 6.1 a 6.3.

CASO_1_PRECIOS = [Decimal("38"), Decimal("45"), Decimal("28")]
CASO_1_UNIDADES = [[558, 434, 248], [594, 462, 264], [630, 490, 280]]

CASO_2_PRECIOS = [Decimal("1.25"), Decimal("0.80"), Decimal("2.10")]
CASO_2_UNIDADES = [[118, 60, 118], [124, 62, 124], [130, 65, 130], [136, 68, 135]]

CASO_3_PRECIOS = [Decimal("12.50"), Decimal("8.00"), Decimal("20.00"), Decimal("5.75")]
CASO_3_UNIDADES = [[118, 89, 59, 30], [124, 93, 62, 31], [130, 98, 65, 32], [136, 102, 68, 33]]


def _brutas_por_periodo(unidades, precios):
    """Llama a ventas_brutas en cada periodo y devuelve la lista de (montos, total)."""
    return [
        _servicios().ventas_brutas(list(zip(periodo, precios))) for periodo in unidades
    ]


class PruebaVentasBrutasCaso1(SimpleTestCase):
    """CP-11 con el Caso 1: 38, 45 y 28 dan 152 262,00 en el trimestre."""

    def test_montos_por_linea_del_primer_periodo(self):
        montos, total = _servicios().ventas_brutas(list(zip(CASO_1_UNIDADES[0], CASO_1_PRECIOS)))
        self.assertEqual(montos, [Decimal("21204.00"), Decimal("19530.00"), Decimal("6944.00")])
        self.assertEqual(total, Decimal("47678.00"))

    def test_totales_por_periodo_y_del_trimestre(self):
        totales = [total for _, total in _brutas_por_periodo(CASO_1_UNIDADES, CASO_1_PRECIOS)]
        self.assertEqual(totales, [Decimal("47678.00"), Decimal("50754.00"), Decimal("53830.00")])
        self.assertEqual(sum(totales), Decimal("152262.00"))


class PruebaVentasBrutasCaso2(SimpleTestCase):
    """CP-11 con el Caso 2: Jugo y Agua dentro de Bebidas, y Snacks sin productos."""

    def test_totales_por_periodo_y_total(self):
        totales = [total for _, total in _brutas_por_periodo(CASO_2_UNIDADES, CASO_2_PRECIOS)]
        self.assertEqual(
            totales,
            [Decimal("443.30"), Decimal("465.00"), Decimal("487.50"), Decimal("507.90")],
        )
        self.assertEqual(sum(totales), Decimal("1903.70"))


class PruebaVentasBrutasCaso3(SimpleTestCase):
    """CP-18: cuatro líneas con precios con centavos."""

    def test_montos_de_x7(self):
        montos, total = _servicios().ventas_brutas(list(zip(CASO_3_UNIDADES[0], CASO_3_PRECIOS)))
        self.assertEqual(
            montos,
            [Decimal("1475.00"), Decimal("712.00"), Decimal("1180.00"), Decimal("172.50")],
        )
        self.assertEqual(total, Decimal("3539.50"))

    def test_totales_por_periodo_y_total(self):
        totales = [total for _, total in _brutas_por_periodo(CASO_3_UNIDADES, CASO_3_PRECIOS)]
        self.assertEqual(
            totales,
            [Decimal("3539.50"), Decimal("3712.25"), Decimal("3893.00"), Decimal("4065.75")],
        )
        self.assertEqual(sum(totales), Decimal("15210.50"))


class PruebaVentasBrutasCambioPrecio(SimpleTestCase):
    """CP-19: con Damas a 40 y las mismas unidades, las ventas brutas son 155 826,00."""

    def test_total_con_el_precio_nuevo(self):
        precios = [Decimal("40"), Decimal("45"), Decimal("28")]
        totales = [total for _, total in _brutas_por_periodo(CASO_1_UNIDADES, precios)]
        self.assertEqual(sum(totales), Decimal("155826.00"))


class PruebaPrecioFaltante(SimpleTestCase):
    """CP-20: si falta un precio no se calcula ningún monto."""

    def test_caso_1_sin_el_precio_de_la_tercera_linea(self):
        s = _servicios()
        with self.assertRaises(s.PrecioFaltante) as contexto:
            s.ventas_brutas(list(zip(CASO_1_UNIDADES[0], CASO_1_PRECIOS[:2] + [None])))
        self.assertEqual(contexto.exception.posiciones, [2])
        self.assertEqual(str(contexto.exception), "Falta el precio de una o más líneas.")

    def test_lista_todas_las_posiciones_que_faltan(self):
        s = _servicios()
        with self.assertRaises(s.PrecioFaltante) as contexto:
            s.ventas_brutas([(10, None), (5, Decimal("2.00")), (0, None)])
        self.assertEqual(contexto.exception.posiciones, [0, 2])

    def test_se_atrapa_como_value_error(self):
        with self.assertRaises(ValueError):
            _servicios().ventas_brutas([(1, None)])


class PruebaVentasBrutasCuadre(SimpleTestCase):
    """Criterio 3: la suma por categorías coincide con la suma por periodos."""

    def comprobar(self, unidades, precios, esperado):
        resultados = _brutas_por_periodo(unidades, precios)
        por_periodos = sum(total for _, total in resultados)
        por_lineas = sum(sum(columna) for columna in zip(*(montos for montos, _ in resultados)))
        self.assertEqual(por_periodos, esperado)
        self.assertEqual(por_lineas, esperado)

    def test_caso_1(self):
        self.comprobar(CASO_1_UNIDADES, CASO_1_PRECIOS, Decimal("152262.00"))

    def test_caso_2(self):
        self.comprobar(CASO_2_UNIDADES, CASO_2_PRECIOS, Decimal("1903.70"))


class PruebaVentasBrutasEntradas(SimpleTestCase):
    """Entradas límite e inválidas (regla 3.3)."""

    def test_lista_vacia(self):
        self.assertEqual(_servicios().ventas_brutas([]), ([], Decimal("0.00")))

    def test_cero_unidades_dan_cero_y_los_montos_tienen_dos_decimales(self):
        montos, total = _servicios().ventas_brutas([(0, Decimal("3.5")), (3, "1.1")])
        self.assertEqual(montos, [Decimal("0.00"), Decimal("3.30")])
        self.assertEqual(total, Decimal("3.30"))
        for valor in montos + [total]:
            self.assertIsInstance(valor, Decimal)
            self.assertEqual(valor.as_tuple().exponent, -2)

    def test_rechaza_float(self):
        with self.assertRaises(TypeError):
            _servicios().ventas_brutas([(1, 2.5)])

    def test_rechaza_unidades_negativas_o_no_enteras(self):
        for unidades in (-1, True, Decimal("1.5"), "3"):
            with self.subTest(unidades=unidades):
                with self.assertRaises(ValueError):
                    _servicios().ventas_brutas([(unidades, Decimal("1.00"))])

    def test_rechaza_precio_cero_o_negativo(self):
        for precio in (Decimal("0"), Decimal("-1.00")):
            with self.subTest(precio=precio):
                with self.assertRaises(ValueError):
                    _servicios().ventas_brutas([(1, precio)])


# Contado y crédito (HU-30, TI-30.1): CP-12, por periodo.
# (ventas netas, contado, crédito) de cada periodo (secciones 6.1 y 6.2 del PLAN).
CP_12 = [
    (
        "Caso 1",
        "60",
        [
            ("47678.00", "28606.80", "19071.20"),
            ("49625.40", "29775.24", "19850.16"),
            ("52712.80", "31627.68", "21085.12"),
        ],
        ("90009.72", "60006.48"),
    ),
    (
        "Caso 2",
        "70",
        [
            ("443.30", "310.31", "132.99"),
            ("438.96", "307.27", "131.69"),
            ("487.50", "341.25", "146.25"),
            ("507.90", "355.53", "152.37"),
        ],
        ("1314.36", "563.30"),
    ),
]


class PruebaContadoCredito(SimpleTestCase):
    """Paso 11: contado = redondeo(ventas netas × %); crédito = ventas netas − contado."""

    def calcular(self, ventas_netas, porcentaje):
        return _servicios().contado_credito(Decimal(ventas_netas), Decimal(porcentaje))

    def test_cp_12_por_periodo(self):
        for caso, porcentaje, periodos, _ in CP_12:
            for ventas_netas, contado, credito in periodos:
                with self.subTest(caso=caso, ventas_netas=ventas_netas):
                    self.assertEqual(
                        self.calcular(ventas_netas, porcentaje),
                        (Decimal(contado), Decimal(credito)),
                    )

    def test_cp_12_totales_sumando_los_periodos(self):
        for caso, porcentaje, periodos, totales in CP_12:
            with self.subTest(caso=caso):
                montos = [self.calcular(netas, porcentaje) for netas, _, _ in periodos]
                self.assertEqual(
                    (sum(contado for contado, _ in montos), sum(credito for _, credito in montos)),
                    (Decimal(totales[0]), Decimal(totales[1])),
                )

    def test_contado_mas_credito_es_igual_a_las_ventas_netas(self):
        for caso, porcentaje, periodos, _ in CP_12:
            # 33,33 obliga a redondear: el crédito absorbe la diferencia.
            for valor in (porcentaje, "33.33"):
                for ventas_netas, _, _ in periodos:
                    with self.subTest(caso=caso, porcentaje=valor, ventas_netas=ventas_netas):
                        self.assertEqual(
                            sum(self.calcular(ventas_netas, valor)), Decimal(ventas_netas)
                        )

    def test_cero_y_cien_por_ciento(self):
        self.assertEqual(self.calcular("443.30", "0"), (Decimal("0.00"), Decimal("443.30")))
        self.assertEqual(self.calcular("443.30", "100"), (Decimal("443.30"), Decimal("0.00")))

    def test_medio_centavo_sube(self):
        # 0,05 al 50 % es 0,025: contado 0,03 (no 0,02, como daría el redondeo bancario).
        self.assertEqual(self.calcular("0.05", "50"), (Decimal("0.03"), Decimal("0.02")))

    def test_rechaza_float(self):
        contado_credito = _servicios().contado_credito
        with self.assertRaises(TypeError):
            contado_credito(443.30, Decimal("70"))
        with self.assertRaises(TypeError):
            contado_credito(Decimal("443.30"), 70.0)


# Descuentos y ventas netas (HU-29, TI-29.1): paso 10, CP-11 y CP-19.
# Porcentajes de la sección 6: Caso 1, Damas 5 % en X = 7, Caballeros 4 % y
# Niños 3 % en X = 8; Caso 2, Snacks 10 % en X = 8.

CASO_1_DESCUENTOS = [
    [Decimal("0"), Decimal("0"), Decimal("0")],
    [Decimal("5"), Decimal("0"), Decimal("0")],
    [Decimal("0"), Decimal("4"), Decimal("3")],
]
CASO_2_DESCUENTOS = [
    [Decimal("0"), Decimal("0"), Decimal("0")],
    [Decimal("0"), Decimal("0"), Decimal("10")],
    [Decimal("0"), Decimal("0"), Decimal("0")],
    [Decimal("0"), Decimal("0"), Decimal("0")],
]


def _descuentos_por_periodo(unidades, precios, porcentajes):
    """Ventas brutas de HU-14 y luego aplicar_descuentos en cada periodo."""
    return [
        _servicios().aplicar_descuentos(list(zip(montos, porcentajes_periodo)))
        for (montos, _total), porcentajes_periodo in zip(
            _brutas_por_periodo(unidades, precios), porcentajes
        )
    ]


class PruebaDescuentosCaso1(SimpleTestCase):
    """CP-11 con el Caso 1: 152 262,00 − 2 245,80 = 150 016,20."""

    def setUp(self):
        self.periodos = _descuentos_por_periodo(CASO_1_UNIDADES, CASO_1_PRECIOS, CASO_1_DESCUENTOS)

    def test_damas_en_x_7_con_5_por_ciento(self):
        descuentos, netas, _, _ = self.periodos[1]
        self.assertEqual(descuentos[0], Decimal("1128.60"))
        self.assertEqual(netas[0], Decimal("21443.40"))

    def test_caballeros_y_ninos_en_x_8(self):
        descuentos, _, total, _ = self.periodos[2]
        self.assertEqual(descuentos, [Decimal("0.00"), Decimal("882.00"), Decimal("235.20")])
        self.assertEqual(total, Decimal("1117.20"))

    def test_descuentos_por_periodo_y_trimestre(self):
        totales = [total for _, _, total, _ in self.periodos]
        self.assertEqual(totales, [Decimal("0.00"), Decimal("1128.60"), Decimal("1117.20")])
        self.assertEqual(sum(totales), Decimal("2245.80"))

    def test_netas_por_periodo_y_trimestre(self):
        netas = [total for _, _, _, total in self.periodos]
        self.assertEqual(netas, [Decimal("47678.00"), Decimal("49625.40"), Decimal("52712.80")])
        self.assertEqual(sum(netas), Decimal("150016.20"))


class PruebaDescuentosCaso2(SimpleTestCase):
    """CP-11 con el Caso 2: 1 903,70 − 26,04 = 1 877,66."""

    def setUp(self):
        self.periodos = _descuentos_por_periodo(CASO_2_UNIDADES, CASO_2_PRECIOS, CASO_2_DESCUENTOS)

    def test_snacks_en_x_8_con_10_por_ciento(self):
        descuentos, netas, _, _ = self.periodos[1]
        self.assertEqual(descuentos[2], Decimal("26.04"))
        self.assertEqual(netas[2], Decimal("234.36"))

    def test_descuentos_por_periodo(self):
        totales = [total for _, _, total, _ in self.periodos]
        self.assertEqual(
            totales, [Decimal("0.00"), Decimal("26.04"), Decimal("0.00"), Decimal("0.00")]
        )
        self.assertEqual(sum(totales), Decimal("26.04"))

    def test_netas_por_periodo(self):
        netas = [total for _, _, _, total in self.periodos]
        self.assertEqual(
            netas, [Decimal("443.30"), Decimal("438.96"), Decimal("487.50"), Decimal("507.90")]
        )
        self.assertEqual(sum(netas), Decimal("1877.66"))


class PruebaDescuentosCambioPrecio(SimpleTestCase):
    """CP-19: Caso 1 con Damas de 38 a 40 y los mismos descuentos."""

    def test_descuentos_y_netas_con_damas_a_40(self):
        precios = [Decimal("40"), Decimal("45"), Decimal("28")]
        periodos = _descuentos_por_periodo(CASO_1_UNIDADES, precios, CASO_1_DESCUENTOS)
        self.assertEqual(sum(total for _, _, total, _ in periodos), Decimal("2305.20"))
        self.assertEqual(sum(total for _, _, _, total in periodos), Decimal("153520.80"))


class PruebaDescuentosLimites(SimpleTestCase):
    """Criterio 1: de 0 % a 100 %; montos en Decimal con 2 decimales y ROUND_HALF_UP."""

    def calcular(self, lineas):
        return _servicios().aplicar_descuentos(lineas)

    def test_cero_por_ciento_deja_la_neta_igual_a_la_bruta(self):
        descuentos, netas, _, _ = self.calcular([(Decimal("47678.00"), Decimal("0"))])
        self.assertEqual(descuentos, [Decimal("0.00")])
        self.assertEqual(netas, [Decimal("47678.00")])

    def test_cien_por_ciento_deja_la_neta_en_cero(self):
        descuentos, netas, _, _ = self.calcular([(Decimal("22572.00"), Decimal("100"))])
        self.assertEqual(descuentos, [Decimal("22572.00")])
        self.assertEqual(netas, [Decimal("0.00")])

    def test_neta_mas_descuento_es_la_bruta(self):
        lineas = [(Decimal("22572.00"), Decimal("5")), (Decimal("260.40"), Decimal("10")),
                  (Decimal("7840.00"), Decimal("3.33"))]
        descuentos, netas, total_descuentos, total_netas = self.calcular(lineas)
        for (bruta, _), descuento, neta in zip(lineas, descuentos, netas):
            self.assertEqual(descuento + neta, bruta)
        self.assertEqual(total_descuentos + total_netas, sum(bruta for bruta, _ in lineas))

    def test_montos_decimal_con_dos_decimales(self):
        descuentos, netas, total_descuentos, total_netas = self.calcular(
            [(Decimal("100"), Decimal("12.5"))]
        )
        for valor in descuentos + netas + [total_descuentos, total_netas]:
            self.assertIsInstance(valor, Decimal)
            self.assertEqual(valor.as_tuple().exponent, -2)

    def test_redondeo_aritmetico_del_medio_centavo(self):
        descuentos, netas, _, _ = self.calcular([(Decimal("0.10"), Decimal("5"))])
        self.assertEqual(descuentos, [Decimal("0.01")])
        self.assertEqual(netas, [Decimal("0.09")])


class PruebaDescuentosEntradas(SimpleTestCase):
    """Entradas inválidas: se rechazan sin devolver resultados parciales."""

    def calcular(self, lineas):
        return _servicios().aplicar_descuentos(lineas)

    def test_lista_vacia(self):
        self.assertEqual(self.calcular([]), ([], [], Decimal("0.00"), Decimal("0.00")))

    def test_porcentaje_fuera_de_rango_o_vacio(self):
        for porcentaje in (Decimal("-0.01"), Decimal("100.01"), None):
            with self.subTest(porcentaje=porcentaje), self.assertRaises(ValueError):
                self.calcular([(Decimal("100.00"), porcentaje)])

    def test_ventas_brutas_negativas_o_vacias(self):
        for bruta in (Decimal("-1.00"), None):
            with self.subTest(bruta=bruta), self.assertRaises(ValueError):
                self.calcular([(bruta, Decimal("5"))])

    def test_float_se_rechaza(self):
        with self.assertRaises(TypeError):
            self.calcular([(100.0, Decimal("5"))])
        with self.assertRaises(TypeError):
            self.calcular([(Decimal("100.00"), 5.0)])

    def test_una_linea_invalida_rechaza_todo_el_periodo(self):
        with self.assertRaises(ValueError):
            self.calcular([(Decimal("100.00"), Decimal("5")), (Decimal("50.00"), Decimal("101"))])


# Cuadre e indicadores (HU-15, TI-15.1): paso 13, CP-11 y CP-12.
# Los periodos se arman con las unidades por línea y los montos de las
# secciones 6.1 a 6.3 del PLAN que ya usan las pruebas anteriores.


def _periodo(lineas, brutas, descuento, netas, contado=None, credito=None):
    """Un periodo como lo reciben controles_cuadre e indicadores; None es un dato que falta."""
    montos = {
        "ventas_brutas": brutas,
        "descuento": descuento,
        "ventas_netas": netas,
        "contado": contado,
        "credito": credito,
    }
    return {
        "unidades": sum(lineas),
        "unidades_lineas": list(lineas),
        **{campo: None if monto is None else Decimal(monto) for campo, monto in montos.items()},
    }


def _resumen_caso_1():
    return [
        _periodo(CASO_1_UNIDADES[0], "47678.00", "0.00", "47678.00", "28606.80", "19071.20"),
        _periodo(CASO_1_UNIDADES[1], "50754.00", "1128.60", "49625.40", "29775.24", "19850.16"),
        _periodo(CASO_1_UNIDADES[2], "53830.00", "1117.20", "52712.80", "31627.68", "21085.12"),
    ]


def _resumen_caso_2():
    return [
        _periodo(CASO_2_UNIDADES[0], "443.30", "0.00", "443.30", "310.31", "132.99"),
        _periodo(CASO_2_UNIDADES[1], "465.00", "26.04", "438.96", "307.27", "131.69"),
        _periodo(CASO_2_UNIDADES[2], "487.50", "0.00", "487.50", "341.25", "146.25"),
        _periodo(CASO_2_UNIDADES[3], "507.90", "0.00", "507.90", "355.53", "152.37"),
    ]


def _resumen_caso_3():
    """Sin descuentos y sin % de contado: contado y crédito faltan."""
    brutas = ["3539.50", "3712.25", "3893.00", "4065.75"]
    return [
        _periodo(lineas, monto, "0.00", monto) for lineas, monto in zip(CASO_3_UNIDADES, brutas)
    ]


def _resumen_sin_montos():
    """CP-20: sin un precio se conservan las unidades y faltan todos los montos."""
    return [_periodo(lineas, None, None, None) for lineas in CASO_1_UNIDADES]


class PruebaControlesCuadre(SimpleTestCase):
    """CP-11 y CP-12: los tres controles se cumplen en los Casos 1 y 2."""

    def test_casos_1_y_2_cuadran(self):
        for caso, periodos in (("Caso 1", _resumen_caso_1()), ("Caso 2", _resumen_caso_2())):
            with self.subTest(caso=caso):
                self.assertEqual(
                    _servicios().controles_cuadre(periodos),
                    {"unidades": True, "descuentos": True, "contado_credito": True},
                )


class PruebaCuadreNoCumple(SimpleTestCase):
    """Una diferencia mínima en un solo periodo hace fallar solo su control."""

    def comprobar(self, campo, diferencia, control):
        periodos = _resumen_caso_1()
        periodos[1][campo] += diferencia
        esperado = {"unidades": True, "descuentos": True, "contado_credito": True, control: False}
        self.assertEqual(_servicios().controles_cuadre(periodos), esperado)

    def test_una_unidad_de_diferencia(self):
        self.comprobar("unidades", 1, "unidades")

    def test_un_centavo_en_el_descuento(self):
        self.comprobar("descuento", Decimal("0.01"), "descuentos")

    def test_un_centavo_en_el_credito(self):
        self.comprobar("credito", Decimal("-0.01"), "contado_credito")

    def test_diferencias_que_se_compensan_entre_periodos_no_cuadran(self):
        # Los totales coinciden, pero el control se comprueba periodo por periodo.
        periodos = _resumen_caso_1()
        periodos[0]["unidades"] += 1
        periodos[1]["unidades"] -= 1
        self.assertIs(_servicios().controles_cuadre(periodos)["unidades"], False)


class PruebaCuadreConDatosFaltantes(SimpleTestCase):
    """Lo que no se puede comprobar queda en None, nunca en True ni en False."""

    SIN_COMPROBAR = {"unidades": None, "descuentos": None, "contado_credito": None}

    def test_sin_montos_no_se_comprueba_nada(self):
        self.assertEqual(
            _servicios().controles_cuadre(_resumen_sin_montos()), self.SIN_COMPROBAR
        )

    def test_basta_un_periodo_sin_montos(self):
        periodos = _resumen_caso_1()
        periodos[2] = _resumen_sin_montos()[2]
        self.assertEqual(_servicios().controles_cuadre(periodos), self.SIN_COMPROBAR)

    def test_sin_porcentaje_de_contado_solo_falta_ese_control(self):
        self.assertEqual(
            _servicios().controles_cuadre(_resumen_caso_3()),
            {"unidades": True, "descuentos": True, "contado_credito": None},
        )

    def test_cero_por_ciento_de_contado_si_se_comprueba(self):
        periodos = [_periodo([10], "100.00", "0.00", "100.00", "0.00", "100.00")]
        self.assertIs(_servicios().controles_cuadre(periodos)["contado_credito"], True)

    def test_sin_periodos(self):
        self.assertEqual(_servicios().controles_cuadre([]), self.SIN_COMPROBAR)


# Ventas brutas por categoría, en orden: unidades totales por precio (secciones 6.1 y 6.2).
CASO_1_POR_CATEGORIA = [
    ("Damas", Decimal("67716.00")),
    ("Caballeros", Decimal("62370.00")),
    ("Niños", Decimal("22176.00")),
]
# Bebidas es la suma de sus productos: Jugo 635,00 y Agua 204,00.
CASO_2_POR_CATEGORIA = [("Bebidas", Decimal("839.00")), ("Snacks", Decimal("1064.70"))]


class PruebaIndicadores(SimpleTestCase):
    """Criterio 2, con los montos de CP-11 y CP-12."""

    def test_caso_1(self):
        # Valores de la sección 7.2 del PLAN.
        self.assertEqual(
            _servicios().indicadores(_resumen_caso_1(), CASO_1_POR_CATEGORIA),
            {
                "precio_promedio": Decimal("38.45"),
                "crecimiento_ventas_netas": Decimal("10.56"),
                "porcentaje_descuento": Decimal("1.47"),
                "categoria_lider": "Damas",
            },
        )

    def test_caso_2(self):
        # El PLAN no trae estos valores: salen de aplicar el paso 13 a la sección 6.2.
        self.assertEqual(
            _servicios().indicadores(_resumen_caso_2(), CASO_2_POR_CATEGORIA),
            {
                "precio_promedio": Decimal("1.50"),
                "crecimiento_ventas_netas": Decimal("14.57"),
                "porcentaje_descuento": Decimal("1.37"),
                "categoria_lider": "Snacks",
            },
        )

    def test_las_categorias_suman_las_ventas_brutas(self):
        # Comprueba los datos de esta prueba contra los totales de CP-11.
        self.assertEqual(sum(monto for _, monto in CASO_1_POR_CATEGORIA), Decimal("152262.00"))
        self.assertEqual(sum(monto for _, monto in CASO_2_POR_CATEGORIA), Decimal("1903.70"))


class PruebaIndicadoresVacios(SimpleTestCase):
    """Lo que dividiría entre 0 queda vacío, y solo eso."""

    def vacios(self, periodos, por_categoria=(("General", Decimal("1.00")),)):
        resultado = _servicios().indicadores(periodos, list(por_categoria))
        return {nombre for nombre, valor in resultado.items() if valor is None}

    def test_un_solo_periodo_no_tiene_crecimiento(self):
        self.assertEqual(self.vacios(_resumen_caso_1()[:1]), {"crecimiento_ventas_netas"})

    def test_primer_periodo_con_ventas_netas_en_cero(self):
        periodos = [
            _periodo([10], "100.00", "100.00", "0.00"),
            _periodo([10], "100.00", "0.00", "100.00"),
        ]
        self.assertEqual(self.vacios(periodos), {"crecimiento_ventas_netas"})

    def test_sin_unidades_ni_ventas(self):
        periodos = [_periodo([0], "0.00", "0.00", "0.00")] * 2
        self.assertEqual(
            self.vacios(periodos),
            {"precio_promedio", "crecimiento_ventas_netas", "porcentaje_descuento"},
        )

    def test_ventas_brutas_en_cero_con_unidades(self):
        # Una unidad a un precio que redondea a 0: el promedio es 0, no vacío.
        resultado = _servicios().indicadores([_periodo([1], "0.00", "0.00", "0.00")], [])
        self.assertEqual(resultado["precio_promedio"], Decimal("0.00"))
        self.assertIsNone(resultado["porcentaje_descuento"])

    def test_sin_montos_todo_queda_vacio(self):
        self.assertEqual(
            self.vacios(_resumen_sin_montos(), []),
            {
                "precio_promedio",
                "crecimiento_ventas_netas",
                "porcentaje_descuento",
                "categoria_lider",
            },
        )

    def test_sin_porcentaje_de_contado_no_cambian(self):
        con_contado = _resumen_caso_1()
        sin_contado = [{**p, "contado": None, "credito": None} for p in con_contado]
        self.assertEqual(
            _servicios().indicadores(sin_contado, CASO_1_POR_CATEGORIA),
            _servicios().indicadores(con_contado, CASO_1_POR_CATEGORIA),
        )


class PruebaCategoriaLider(SimpleTestCase):
    """Mayores ventas brutas; en un empate, la primera en orden."""

    def lider(self, por_categoria):
        return _servicios().indicadores(_resumen_caso_1(), por_categoria)["categoria_lider"]

    def test_empate_gana_la_primera_en_orden(self):
        self.assertEqual(
            self.lider([("Z", Decimal("5")), ("M", Decimal("9")), ("A", Decimal("9"))]), "M"
        )

    def test_todas_en_cero_gana_la_primera(self):
        self.assertEqual(self.lider([("Z", Decimal("0")), ("A", Decimal("0"))]), "Z")

    def test_sin_categorias(self):
        self.assertIsNone(self.lider([]))


class PruebaResumenEntradas(SimpleTestCase):
    """Entradas límite e inválidas (regla 3.3)."""

    def test_rechaza_float(self):
        s = _servicios()
        periodo = {**_resumen_caso_1()[0], "ventas_brutas": 47678.0}
        with self.assertRaises(TypeError):
            s.controles_cuadre([periodo])
        with self.assertRaises(TypeError):
            s.indicadores([periodo], [])
        with self.assertRaises(TypeError):
            s.indicadores(_resumen_caso_1(), [("General", 1.5)])

    def test_rechaza_unidades_invalidas(self):
        s = _servicios()
        for unidades in (-1, Decimal("1.5"), True):
            for cambio in ({"unidades": unidades}, {"unidades_lineas": [unidades]}):
                periodo = {**_resumen_caso_1()[0], **cambio}
                with self.subTest(cambio=cambio):
                    with self.assertRaises(ValueError):
                        s.controles_cuadre([periodo])
                    with self.assertRaises(ValueError):
                        s.indicadores([periodo], [])

    def test_sin_periodos(self):
        self.assertEqual(
            set(_servicios().indicadores([], []).values()), {None}
        )

    def test_crecimiento_negativo(self):
        periodos = [
            _periodo([10], "200.00", "0.00", "200.00"),
            _periodo([10], "150.00", "0.00", "150.00"),
        ]
        self.assertEqual(
            _servicios().indicadores(periodos, [])["crecimiento_ventas_netas"], Decimal("-25.00")
        )

    def test_medio_centavo_sube_y_hay_dos_decimales(self):
        # 0,25 ÷ 2 = 0,125: sube a 0,13 (el redondeo bancario daría 0,12).
        resultado = _servicios().indicadores([_periodo([2], "0.25", "0.00", "0.25")], [])
        self.assertEqual(str(resultado["precio_promedio"]), "0.13")
        self.assertEqual(str(resultado["porcentaje_descuento"]), "0.00")


# Disponibilidad (HU-28, TI-28.1). Paso 12 de la sección 5.


class PruebaCompararDisponibilidad(SimpleTestCase):
    """CP-13 y criterio 2: cuántas unidades faltan en un periodo."""

    def faltan(self, unidades, disponibilidad):
        s = _servicios()
        return [s.comparar_disponibilidad(valor, disponibilidad) for valor in unidades]

    def test_cp_13_caso_1(self):
        self.assertEqual(self.faltan(CASO_1_PROYECTADO, 1300), [0, 20, 100])

    def test_cp_13_caso_2(self):
        self.assertEqual(self.faltan(CASOS_2_Y_3_PROYECTADO, 320), [0, 0, 5, 19])

    def test_criterio_2(self):
        self.assertEqual(self.faltan([1400], 1200), [200])

    def test_limites(self):
        casos = [(1400, 1400, 0), (1400, 1399, 1), (1400, 0, 1400), (0, 0, 0), (0, 5, 0)]
        for unidades, disponibilidad, esperado in casos:
            with self.subTest(unidades=unidades, disponibilidad=disponibilidad):
                self.assertEqual(self.faltan([unidades], disponibilidad), [esperado])

    def test_sin_dato_no_se_compara(self):
        self.assertEqual(self.faltan([1400, 0], None), [None, None])

    def test_rechaza_lo_que_no_es_un_entero_mayor_o_igual_a_0(self):
        s = _servicios()
        for malo in (-1, 1.5, "1400", True, Decimal("1400")):
            with self.subTest(malo=malo):
                with self.assertRaises(ValueError):
                    s.comparar_disponibilidad(malo, 1200)
                with self.assertRaises(ValueError):
                    s.comparar_disponibilidad(1400, malo)
