package predicont.espoch.pantallas.graficos

import java.io.File
import javax.xml.parsers.DocumentBuilderFactory
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import org.w3c.dom.Element
import predicont.espoch.Caso
import predicont.espoch.Casos
import predicont.espoch.R
import predicont.espoch.datos.remoto.Categoria
import predicont.espoch.datos.remoto.PeriodoPresupuesto
import predicont.espoch.pantallas.comun.Texto

/** "Ver cómo se calculó" (CP-33). Compara lo mismo que se lee en la pantalla, línea por línea. */
class CuentaTest {

    private val calzado = Casos.empresas[0]
    private val alimentos = Casos.empresas[1]

    /** Los textos de la app. Se leen del archivo porque el orden de los números de una cuenta está ahí. */
    private val textos: Map<Int, String> by lazy {
        val archivo = DocumentBuilderFactory.newInstance().newDocumentBuilder()
            .parse(File("src/main/res/values/textos_graficos.xml"))
        val nodos = archivo.getElementsByTagName("string")
        (0 until nodos.length).map { nodos.item(it) as Element }
            .associate { R.string::class.java.getField(it.getAttribute("name")).getInt(null) to it.textContent }
    }

    private fun leer(texto: Texto): String = when (texto) {
        is Texto.Propio -> textos.getValue(texto.id).format(*texto.datos.toTypedArray())
        is Texto.DeLaApi -> texto.valor
    }.replace('\u00A0', ' ')

    private fun leer(cuenta: Cuenta?): List<String> {
        val pasos = listOfNotNull(cuenta?.parte, cuenta?.periodo).flatMap { listOf(it.titulo, it.valor, it.nota) }
        return (pasos + cuenta?.vendido).filterNotNull().map(::leer)
    }

    private fun elegir(caso: Caso, nombre: String, periodo: Int?): Seleccion {
        val (categoria, producto) = caso.buscar(nombre)
        return Seleccion(categoria, producto, periodo)
    }

    private fun cuentaDe(caso: Caso, nombre: String, periodo: Int? = null): Cuenta? {
        val empresa = if (caso == Casos.caso2) alimentos else calzado
        return cuenta(empresa, caso.datos, caso.presupuesto, caso.proyeccion, elegir(caso, nombre, periodo))
    }

    /** El primer periodo por vender del Caso 1, con otra recta y otras unidades. */
    private fun conOtraRecta(a: String, b: String, ecuacion: String, unidades: Long): List<String> {
        val caso = Casos.caso1
        val periodo = caso.presupuesto.periodos.first().run { copy(total = total.copy(unidades = unidades)) }
        return leer(
            cuenta(
                calzado,
                caso.datos,
                caso.presupuesto.copy(periodos = listOf(periodo)),
                caso.proyeccion.copy(a = a.toBigDecimal(), b = b.toBigDecimal(), ecuacion = ecuacion),
                Seleccion(),
            ),
        )
    }

    // Un periodo por vender

    @Test
    fun `con Todo se leen la ecuacion, que es X y la cuenta del periodo`() {
        val esperado1 = listOf(
            "Ecuación de la tendencia",
            "Y = 760,0000 + 80,0000X",
            "X es el número del mes: enero es 1 y mayo es 5.",
            "En agosto, X es 8",
            "760 + 80 × 8 = 1 400",
            "Son 1 400 pares.",
        )
        assertEquals(esperado1, leer(cuentaDe(Casos.caso1, "Todo", 8)))

        val esperado2 = listOf(
            "Ecuación de la tendencia",
            "Y = 195,4667 + 14,3429X",
            "X es el número del trimestre: T1 es 1 y T6 es 6.",
            "En T8, X es 8",
            "195,4667 + 14,3429 × 8 = 310,21",
            "Se redondea a 310 unidades.",
        )
        assertEquals(esperado2, leer(cuentaDe(Casos.caso2, "Todo", 8)))
    }

    @Test
    fun `una categoria sin productos lleva su participacion en el total`() {
        val damas = listOf(
            "Parte de Damas en el total",
            "45 %",
            "En agosto",
            "45 % de 1 400 = 630 pares",
            "El total sale de la ecuación de la tendencia.",
        )
        assertEquals(damas, leer(cuentaDe(Casos.caso1, "Damas", 8)))

        val snacks = listOf(
            "Parte de Snacks en el total",
            "39,96 %",
            "En T8",
            "39,96 % de 310 = 124 unidades",
            "El total sale de la ecuación de la tendencia.",
        )
        assertEquals(snacks, leer(cuentaDe(Casos.caso2, "Snacks", 8)))
    }

    @Test
    fun `una categoria con productos lleva el porcentaje del circulo`() {
        val bebidas = listOf(
            "Parte de Bebidas en el total",
            "60 %",
            "En T8",
            "186 de 310 unidades",
            "El total sale de la ecuación de la tendencia.",
        )
        assertEquals(bebidas, leer(cuentaDe(Casos.caso2, "Bebidas", 8)))
    }

    @Test
    fun `el porcentaje del circulo suma todos los periodos por vender`() {
        val caso = Casos.caso2
        val (t7, t8) = caso.presupuesto.periodos
        fun diezUnidades(periodo: PeriodoPresupuesto, vararg deCadaLinea: Long) = periodo.copy(
            total = periodo.total.copy(unidades = 10),
            lineas = periodo.lineas.zip(deCadaLinea.toList()) { linea, unidades -> linea.copy(unidades = unidades) },
        )
        // Bebidas tiene 3 de 10 y después 7 de 10: entre los dos, la mitad.
        val periodos = listOf(diezUnidades(t7, 1, 2, 7), diezUnidades(t8, 3, 4, 3))
        val presupuesto = caso.presupuesto.copy(periodos = periodos)

        val leida = leer(cuenta(alimentos, caso.datos, presupuesto, caso.proyeccion, elegir(caso, "Bebidas", 7)))
        assertEquals(listOf("50 %", "En T7", "3 de 10 unidades"), leida.subList(1, 4))
    }

    @Test
    fun `un producto lleva su participacion dentro de la categoria`() {
        val jugo = listOf(
            "Parte de Jugo dentro de Bebidas",
            "66,55 %",
            "En T8",
            "66,55 % de 186 = 124 unidades",
            "Primero se calcula Bebidas y después se reparte.",
        )
        assertEquals(jugo, leer(cuentaDe(Casos.caso2, "Jugo", 8)))
    }

    @Test
    fun `en los Casos 1 y 2 cada cuenta da las unidades de la API`() {
        for (caso in listOf(Casos.caso1, Casos.caso2)) {
            for (periodo in caso.presupuesto.periodos) {
                for (linea in periodo.lineas) {
                    val cuenta = leer(cuentaDe(caso, linea.producto ?: linea.categoria, periodo.numero))
                    val unidad = if (caso == Casos.caso1) "pares" else "unidades"
                    assertEquals("$cuenta", "${linea.unidades} $unidad", cuenta[3].substringAfter(" = "))
                }
            }
        }
    }

    @Test
    fun `si las ventas bajan la cuenta lleva el signo menos`() {
        val cp05 = conOtraRecta("600.00000000", "-100.00000000", "Y = 600,0000 − 100,0000X", unidades = 0)
        assertEquals("Y = 600,0000 − 100,0000X", cp05[1])
        assertEquals(listOf("En junio, X es 6", "600 − 100 × 6 = 0", "Son 0 pares."), cp05.drop(3))

        val cp14 = conOtraRecta("100.00000000", "0.00000000", "Y = 100,0000 + 0,0000X", unidades = 100)
        assertEquals(listOf("En junio, X es 6", "100 + 0 × 6 = 100", "Son 100 pares."), cp14.drop(3))
    }

    @Test
    fun `la linea que recibe el remanente explica por que no da la cuenta`() {
        val caso = Casos.caso1
        val periodo = caso.presupuesto.periodos.first()
        val linea = periodo.lineas.last().copy(participacion = "0.2500".toBigDecimal(), unidades = 11)
        val otro = periodo.copy(total = periodo.total.copy(unidades = 50), lineas = periodo.lineas.dropLast(1) + linea)

        val leida = cuenta(
            calzado,
            caso.datos,
            caso.presupuesto.copy(periodos = listOf(otro)),
            caso.proyeccion,
            elegir(caso, linea.categoria, null),
        )

        val esperado = listOf(
            "Parte de Niños en el total",
            "25 %",
            "En junio",
            "25 % de 50 = 12,5",
            "Son 11 pares. Recibe lo que falta para completar el total.",
        )
        assertEquals(esperado, leer(leida))
    }

    // Un periodo vendido

    @Test
    fun `un periodo vendido es el dato real y no lleva cuenta`() {
        val mayo = listOf(
            "Ecuación de la tendencia",
            "Y = 760,0000 + 80,0000X",
            "X es el número del mes: enero es 1 y mayo es 5.",
            "Mayo ya se vendió: es el dato real, no se calcula. Toca un mes por vender para ver su cuenta.",
        )
        assertEquals(mayo, leer(cuentaDe(Casos.caso1, "Todo", 5)))

        val t6 = listOf(
            "Parte de Jugo dentro de Bebidas",
            "66,55 %",
            "T6 ya se vendió: es el dato real, no se calcula. Toca un trimestre por vender para ver su cuenta.",
        )
        assertEquals(t6, leer(cuentaDe(Casos.caso2, "Jugo", 6)))
    }

    @Test
    fun `de un periodo vendido sin ventas registradas no dice que sea el dato real`() {
        val caso = Casos.caso1
        val (damas) = caso.buscar("Damas")
        val sinDamas = caso.datos.copy(
            historial = caso.datos.historial.map { periodo ->
                periodo.copy(lineas = periodo.lineas.filter { it.categoriaId != damas })
            },
        )

        val leida = cuenta(calzado, sinDamas, caso.presupuesto, caso.proyeccion, Seleccion(damas, null, 5))
        assertEquals(listOf("Parte de Damas en el total", "45 %"), leer(leida))
    }

    @Test
    fun `un periodo escrito en minuscula empieza la frase con mayuscula`() {
        val caso = Casos.caso1
        val historial = caso.datos.historial.map { it.copy(etiqueta = it.etiqueta.lowercase()) }
        val datos = caso.datos.copy(historial = historial)

        val leida = leer(cuenta(calzado, datos, caso.presupuesto, caso.proyeccion, Seleccion(periodo = 5)))
        assertTrue(leida.last(), leida.last().startsWith("Mayo ya se vendió"))
    }

    @Test
    fun `lo registrado despues de proyectar sigue llevando su cuenta`() {
        val esperado = listOf(
            "Ecuación de la tendencia",
            "Y = 760,0000 + 80,0000X",
            "X es el número del mes: enero es 1 y mayo es 5.",
            "En junio, X es 6",
            "760 + 80 × 6 = 1 240",
            "Son 1 240 pares.",
        )
        assertEquals(esperado, leer(cuentaDe(Casos.caso1ConJunio, "Todo", 6)))
    }

    // Lo que cambia con la empresa

    @Test
    fun `los textos nombran el tipo de periodo de la empresa`() {
        val esperados = mapOf(
            "SEMANAL" to ("de la semana" to "una semana"),
            "MENSUAL" to ("del mes" to "un mes"),
            "TRIMESTRAL" to ("del trimestre" to "un trimestre"),
            "ANUAL" to ("del año" to "un año"),
            // Uno que esta versión no conozca.
            "DIARIO" to ("del periodo" to "un periodo"),
        )

        for ((tipo, nombres) in esperados) {
            val caso = Casos.caso1
            val empresa = calzado.copy(tipoPeriodo = tipo)
            val leida = leer(cuenta(empresa, caso.datos, caso.presupuesto, caso.proyeccion, Seleccion(periodo = 5)))
            val esperada = listOf(
                "X es el número ${nombres.first}: enero es 1 y mayo es 5.",
                "Mayo ya se vendió: es el dato real, no se calcula. " +
                    "Toca ${nombres.second} por vender para ver su cuenta.",
            )
            assertEquals(esperada, leida.drop(2))
        }
    }

    @Test
    fun `con un solo periodo vendido no se compara con otro`() {
        val caso = Casos.caso1
        val datos = caso.datos.copy(historial = caso.datos.historial.take(1))
        val leida = leer(cuenta(calzado, datos, caso.presupuesto, caso.proyeccion, Seleccion()))
        assertEquals(listOf("Y = 760,0000 + 80,0000X", "En junio, X es 6"), leida.subList(1, 3))
    }

    // Cuando faltan datos

    @Test
    fun `sin la proyeccion solo falta la cuenta de Todo`() {
        val caso = Casos.caso1
        fun leida(nombre: String) = leer(cuenta(calzado, caso.datos, caso.presupuesto, null, elegir(caso, nombre, 8)))

        assertEquals(emptyList<String>(), leida("Todo"))
        assertEquals("45 % de 1 400 = 630 pares", leida("Damas")[3])
    }

    @Test
    fun `sin reparto queda la ecuacion, pero no la parte de una categoria`() {
        val caso = Casos.sinReparto
        assertEquals("0 + 0 × 6 = 0", leer(cuentaDe(caso, "Todo"))[4])
        assertNull(cuentaDe(caso, caso.datos.categorias.first().nombre))
    }

    @Test
    fun `lo que se agrego despues de proyectar no lleva cuenta`() {
        val caso = Casos.caso1
        val nueva = Categoria(99, "Gorras", emptyList())
        val datos = caso.datos.copy(categorias = caso.datos.categorias + nueva)
        assertNull(cuenta(calzado, datos, caso.presupuesto, caso.proyeccion, Seleccion(nueva.id)))
    }
}
