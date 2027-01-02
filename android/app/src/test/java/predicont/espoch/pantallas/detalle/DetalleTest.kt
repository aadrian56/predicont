package predicont.espoch.pantallas.detalle

import java.math.BigDecimal
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import predicont.espoch.Caso
import predicont.espoch.Casos
import predicont.espoch.R
import predicont.espoch.datos.remoto.Categoria
import predicont.espoch.datos.remoto.DatosEmpresa
import predicont.espoch.datos.remoto.LineaPresupuesto
import predicont.espoch.datos.remoto.LineaVendida
import predicont.espoch.datos.remoto.Montos
import predicont.espoch.datos.remoto.PeriodoPresupuesto
import predicont.espoch.datos.remoto.PeriodoVendido
import predicont.espoch.datos.remoto.Presupuesto
import predicont.espoch.datos.remoto.Producto
import predicont.espoch.pantallas.comun.Diferencia
import predicont.espoch.pantallas.comun.Texto
import predicont.espoch.pantallas.comun.descuentoDe

/** Las barras y el detalle de cada periodo. Los valores son los de HU-22, sección 1. */
class DetalleTest {

    private val pares = Casos.empresas.first { it.unidadMedida == "pares" }
    private val otra = pares.copy(unidadMedida = "unidades")

    private fun empresaDe(caso: Caso) = if (caso === Casos.caso2) otra else pares

    private fun ver(caso: Caso, periodo: Int, datos: DatosEmpresa = caso.datos, presupuesto: Presupuesto = caso.presupuesto) =
        detalle(empresaDe(caso), datos, presupuesto, periodo)

    /** Los espacios de los números no dejan partirlos. Aquí se comparan como uno normal. */
    private fun String.normal() = replace('\u00A0', ' ')

    private fun dato(texto: Texto?) = (texto as Texto.Propio?)?.datos?.single()?.normal()

    private fun signo(diferencia: Diferencia?) = diferencia?.cantidad?.let { if (it > 0) "+$it" else "$it" }

    /** Todo lo que se lee de un periodo, una fila por línea: "Damas | 45 % | 558 pares | 21 204,00 USD | - | +31". */
    private fun filas(detalle: DetallePeriodo): List<String> {
        fun fila(vararg celdas: String?) = celdas.joinToString(" | ") { it?.normal() ?: "-" }

        val total = fila(
            detalle.etiqueta, detalle.unidades, dato(detalle.ventasBrutas), dato(detalle.descuento), signo(detalle.diferencia),
        )
        return listOf(total) + detalle.categorias.flatMap { c ->
            val nombre = if (c.masDinero) "${c.nombre}*" else c.nombre
            listOf(fila(nombre, c.parte, c.unidades, c.ventasBrutas, dato(c.descuento), signo(c.diferencia))) +
                c.productos.map { fila(">${it.nombre}", it.parte, it.unidades, it.ventasBrutas, signo(it.diferencia)) }
        }
    }

    private fun tramos(columna: Columna) = columna.tramos.map { it.posicion to it.unidades }

    /** Una empresa con una categoría por cada cantidad y un periodo por vender. */
    private fun sencilla(vendidas: List<Long>, porVender: List<Long>, brutas: List<String?>): Pair<DatosEmpresa, Presupuesto> {
        val categorias = porVender.indices.map { Categoria(it + 1L, "C${it + 1}", emptyList()) }
        val historial = PeriodoVendido(1, "M1", vendidas.sum(), vendidas.mapIndexed { i, u -> LineaVendida(i + 1L, null, u) })
        val lineas = porVender.mapIndexed { i, unidades ->
            val monto = brutas[i]?.let(::BigDecimal)
            LineaPresupuesto(i + 1L, "C${i + 1}", null, null, BigDecimal.ZERO, unidades, monto, monto?.multiply(BigDecimal("0.10")))
        }
        val total = if (null in brutas) null else brutas.sumOf { BigDecimal(it) }
        val montos = Montos(porVender.sum(), total, total?.multiply(BigDecimal("0.10")), null, null, null)
        return DatosEmpresa(categorias, listOf(historial)) to
            Presupuesto(null, null, listOf(PeriodoPresupuesto(2, "M2", lineas, montos)))
    }

    private fun detalleDe(empresa: Pair<DatosEmpresa, Presupuesto>, periodo: Int = 2) =
        detalle(pares, empresa.first, empresa.second, periodo)

    // Los Casos 1 y 2 (CP-09 y CP-11)

    @Test
    fun `el Caso 1 por vender`() {
        val esperado = listOf(
            "Junio | 1 240 pares | 47 678,00 USD | - | +70",
            "Damas* | 45 % | 558 pares | 21 204,00 USD | - | +31",
            "Caballeros | 35 % | 434 pares | 19 530,00 USD | - | +24",
            "Niños | 20 % | 248 pares | 6 944,00 USD | - | +15",
            "Julio | 1 320 pares | 50 754,00 USD | 1 128,60 USD | +150",
            "Damas* | 45 % | 594 pares | 22 572,00 USD | 1 128,60 USD | +67",
            "Caballeros | 35 % | 462 pares | 20 790,00 USD | - | +52",
            "Niños | 20 % | 264 pares | 7 392,00 USD | - | +31",
            "Agosto | 1 400 pares | 53 830,00 USD | 1 117,20 USD | +230",
            "Damas* | 45 % | 630 pares | 23 940,00 USD | - | +103",
            "Caballeros | 35 % | 490 pares | 22 050,00 USD | 882,00 USD | +80",
            "Niños | 20 % | 280 pares | 7 840,00 USD | 235,20 USD | +47",
        )
        assertEquals(esperado, (6..8).flatMap { filas(ver(Casos.caso1, it)) })
    }

    @Test
    fun `el Caso 1 ya vendido lleva solo unidades y partes`() {
        val esperado = listOf(
            "Enero" to listOf("850", "383", "298", "169"),
            "Febrero" to listOf("920", "414", "322", "184"),
            "Marzo" to listOf("980", "441", "343", "196"),
            "Abril" to listOf("1 080", "486", "378", "216"),
            "Mayo" to listOf("1 170", "527", "410", "233"),
        ).flatMap { (mes, u) ->
            listOf(
                "$mes | ${u[0]} pares | - | - | -",
                "Damas | 45 % | ${u[1]} pares | - | - | -",
                "Caballeros | 35 % | ${u[2]} pares | - | - | -",
                "Niños | 20 % | ${u[3]} pares | - | - | -",
            )
        }
        assertEquals(esperado, (1..5).flatMap { filas(ver(Casos.caso1, it)) })
    }

    @Test
    fun `el Caso 2 por vender, con los productos dentro de su categoria`() {
        val esperado = listOf(
            "T7 | 296 unidades | 443,30 USD | - | +15",
            "Bebidas | 60 % | 178 unidades | 195,50 USD | - | +9",
            ">Jugo | 66 % | 118 unidades | 147,50 USD | +6",
            ">Agua | 34 % | 60 unidades | 48,00 USD | +3",
            "Snacks* | 40 % | 118 unidades | 247,80 USD | - | +6",
            "T8 | 310 unidades | 465,00 USD | 26,04 USD | +29",
            "Bebidas | 60 % | 186 unidades | 204,60 USD | - | +17",
            ">Jugo | 67 % | 124 unidades | 155,00 USD | +12",
            ">Agua | 33 % | 62 unidades | 49,60 USD | +5",
            "Snacks* | 40 % | 124 unidades | 260,40 USD | 26,04 USD | +12",
            "T9 | 325 unidades | 487,50 USD | - | +44",
            "Bebidas | 60 % | 195 unidades | 214,50 USD | - | +26",
            ">Jugo | 67 % | 130 unidades | 162,50 USD | +18",
            ">Agua | 33 % | 65 unidades | 52,00 USD | +8",
            "Snacks* | 40 % | 130 unidades | 273,00 USD | - | +18",
            "T10 | 339 unidades | 507,90 USD | - | +58",
            "Bebidas | 60 % | 204 unidades | 224,40 USD | - | +35",
            ">Jugo | 67 % | 136 unidades | 170,00 USD | +24",
            ">Agua | 33 % | 68 unidades | 54,40 USD | +11",
            "Snacks* | 40 % | 135 unidades | 283,50 USD | - | +23",
        )
        assertEquals(esperado, (7..10).flatMap { filas(ver(Casos.caso2, it)) })
    }

    @Test
    fun `el Caso 2 ya vendido`() {
        val esperado = listOf(
            listOf(210, 126, 84, 42, 84, 67, 33), listOf(230, 138, 92, 46, 92, 67, 33),
            listOf(228, 137, 91, 46, 91, 66, 34), listOf(255, 153, 102, 51, 102, 67, 33),
            listOf(270, 162, 108, 54, 108, 67, 33), listOf(281, 169, 112, 57, 112, 66, 34),
        ).flatMapIndexed { i, u ->
            listOf(
                "T${i + 1} | ${u[0]} unidades | - | - | -",
                "Bebidas | 60 % | ${u[1]} unidades | - | - | -",
                ">Jugo | ${u[5]} % | ${u[2]} unidades | - | -",
                ">Agua | ${u[6]} % | ${u[3]} unidades | - | -",
                "Snacks | 40 % | ${u[4]} unidades | - | - | -",
            )
        }
        assertEquals(esperado, (1..6).flatMap { filas(ver(Casos.caso2, it)) })
    }

    @Test
    fun `las barras llevan todos los periodos, por categoria`() {
        val uno = columnas(Casos.caso1.datos, Casos.caso1.presupuesto)
        assertEquals(listOf(850L, 920L, 980L, 1080L, 1170L, 1240L, 1320L, 1400L), uno.map { it.unidades })
        assertEquals(List(5) { false } + List(3) { true }, uno.map { it.porVender })
        assertEquals(listOf<Pair<Int?, Long>>(0 to 383, 1 to 298, 2 to 169), tramos(uno.first()))
        assertEquals(listOf<Pair<Int?, Long>>(0 to 630, 1 to 490, 2 to 280), tramos(uno.last()))

        val dos = columnas(Casos.caso2.datos, Casos.caso2.presupuesto)
        assertEquals((1..10).map { "T$it" }, dos.map { it.etiqueta })
        assertEquals("los productos van sumados", listOf<Pair<Int?, Long>>(0 to 178, 1 to 118), tramos(dos[6]))
    }

    @Test
    fun `todo cuadra con el resumen`() {
        for (caso in listOf(Casos.caso1, Casos.caso2)) {
            val porVender = columnas(caso.datos, caso.presupuesto).filter { it.porVender }
            assertEquals(caso.resumen.totales.unidades, porVender.sumOf { it.unidades })
            assertEquals(caso.resumen.periodos.map { it.unidades }, porVender.map { it.unidades })
            for (columna in columnas(caso.datos, caso.presupuesto)) {
                assertEquals(columna.etiqueta, columna.unidades, columna.tramos.sumOf { it.unidades })
            }

            val periodos = caso.presupuesto.periodos
            assertEquals(caso.resumen.totales.ventasBrutas, periodos.sumOf { checkNotNull(it.total.ventasBrutas) })
            assertEquals(caso.resumen.totales.descuento, periodos.sumOf { checkNotNull(it.total.descuento) })
            for (periodo in periodos) {
                val ids = caso.datos.categorias.map { it.id }
                assertEquals(periodo.total.descuento, ids.sumOf { checkNotNull(periodo.descuentoDe(it, null)) })
            }
        }
    }

    // Lo que falta

    /** CP-34 */
    @Test
    fun `lo registrado despues de proyectar sale una sola vez, por vender`() {
        val caso = Casos.caso1ConJunio
        val junio = columnas(caso.datos, caso.presupuesto).single { it.etiqueta == "Junio" }

        assertEquals(1240L to true, junio.unidades to junio.porVender)
        for (periodo in 1..8) assertEquals(filas(ver(Casos.caso1, periodo)), filas(ver(caso, periodo)))
    }

    /** CP-20 */
    @Test
    fun `sin un precio se ven todas las unidades y el mensaje de la API`() {
        val caso = Casos.caso1SinPrecio
        val julio = ver(caso, 7)

        val esperado = listOf(
            "Julio | 1 320 pares | — | - | +150",
            "Damas | 45 % | 594 pares | — | - | +67",
            "Caballeros | 35 % | 462 pares | — | - | +52",
            "Niños | 20 % | 264 pares | — | - | +31",
        )
        assertEquals(esperado, filas(julio))
        assertEquals(Texto.DeLaApi("Falta el precio de Niños."), julio.aviso)
        assertNull("lo vendido no lleva dinero", ver(caso, 5).aviso)
        assertEquals(columnas(Casos.caso1.datos, Casos.caso1.presupuesto), columnas(caso.datos, caso.presupuesto))
    }

    /** CP-17 */
    @Test
    fun `sin reparto se ven el total y el mensaje de la API`() {
        val caso = Casos.sinReparto
        val m6 = ver(caso, 6)

        assertEquals(listOf("M6 | 0 pares | — | - | 0"), filas(m6))
        assertEquals(Texto.DeLaApi(checkNotNull(caso.presupuesto.mensaje)), m6.aviso)

        assertEquals(listOf("M5 | 0 pares | - | - | -", "A | — | 0 pares | - | - | -", "B | — | 0 pares | - | - | -"), filas(ver(caso, 5)))
        assertNull(ver(caso, 5).aviso)
    }

    @Test
    fun `sin reparto la barra va en un solo color y lo vendido no cambia`() {
        val caso = Casos.caso1
        val periodos = caso.presupuesto.periodos.map {
            it.copy(lineas = emptyList(), total = Montos(it.total.unidades, null, null, null, null, null))
        }
        val sinReparto = caso.presupuesto.copy(mensaje = "Falta el porcentaje.", periodos = periodos)
        val columnas = columnas(caso.datos, sinReparto)

        assertEquals(listOf<Pair<Int?, Long>>(null to 1240), tramos(columnas[5]))
        assertEquals(listOf("Junio | 1 240 pares | — | - | +70"), filas(ver(caso, 6, presupuesto = sinReparto)))
        assertEquals(listOf<Pair<Int?, Long>>(0 to 527, 1 to 410, 2 to 233), tramos(columnas[4]))
        assertEquals(filas(ver(caso, 5)), filas(ver(caso, 5, presupuesto = sinReparto)))
    }

    @Test
    fun `sin el porcentaje de contado no cambia nada`() {
        val caso = Casos.caso1
        val sinContado = caso.presupuesto.copy(porcentajeContado = null, mensaje = "Falta registrar el porcentaje de contado.")

        assertEquals(ver(caso, 6), ver(caso, 6, presupuesto = sinContado))
    }

    // Reglas

    @Test
    fun `mas dinero va en una sola categoria`() {
        fun conEtiqueta(vararg brutas: String?) =
            detalleDe(sencilla(listOf(5, 5, 5), listOf(5, 5, 5), brutas.toList())).categorias.filter { it.masDinero }.map { it.nombre }

        assertEquals(listOf("C2"), conEtiqueta("10.00", "30.00", "20.00"))
        assertEquals("con empate, la primera", listOf("C2"), conEtiqueta("10.00", "30.00", "30.00"))
        assertEquals(emptyList<String>(), conEtiqueta("0.00", "0.00", "0.00"))
        assertEquals(emptyList<String>(), conEtiqueta("10.00", null, "20.00"))
    }

    @Test
    fun `el descuento de una categoria es la suma de sus productos`() {
        val caso = Casos.caso2
        val t7 = caso.presupuesto.periodos.first()
        val descuentos = mapOf("Jugo" to BigDecimal("14.75"), "Agua" to BigDecimal("2.40"))
        val dos = t7.copy(lineas = t7.lineas.map { it.copy(descuento = descuentos[it.producto] ?: it.descuento) })
        val presupuesto = caso.presupuesto.copy(periodos = listOf(dos))
        assertEquals("17,15 USD", dato(ver(caso, 7, presupuesto = presupuesto).categorias.first().descuento))
    }

    @Test
    fun `la diferencia tambien puede bajar, ser igual o faltar`() {
        val empresa = sencilla(listOf(8, 5, 5), listOf(5, 5, 6), listOf("1.00", "1.00", "1.00"))
        assertEquals(listOf(-3L, 0L, 1L), detalleDe(empresa).categorias.map { it.diferencia?.cantidad })

        val sinHistorial = empresa.first.copy(historial = emptyList()) to empresa.second
        assertNull(detalleDe(sinHistorial).diferencia)
        assertEquals(listOf(null, null, null), detalleDe(sinHistorial).categorias.map { it.diferencia })
    }

    @Test
    fun `la diferencia corta de un producto lleva su signo`() {
        assertEquals(Texto.Propio(R.string.detalle_corta_mas, listOf("6")), corta(Diferencia(6, "T6")))
        assertEquals(Texto.Propio(R.string.detalle_corta_menos, listOf("1\u00A0200")), corta(Diferencia(-1200, "T6")))
        assertEquals(Texto.Propio(R.string.detalle_corta_igual), corta(Diferencia(0, "T6")))
    }

    @Test
    fun `desde la sexta categoria la barra las junta y el detalle no`() {
        val empresa = sencilla(List(7) { 10 }, listOf(10, 20, 30, 40, 50, 60, 70), List(7) { "1.00" })

        val esperado = listOf<Pair<Int?, Long>>(0 to 10, 1 to 20, 2 to 30, 3 to 40, 4 to 50, 5 to 130)
        assertEquals(esperado, tramos(columnas(empresa.first, empresa.second).last()))
        assertEquals((1..7).map { "C$it" }, detalleDe(empresa).categorias.map { it.nombre })
        assertEquals((0..6).toList(), detalleDe(empresa).categorias.map { it.posicion })

        val leyenda = leyenda(empresa.first)
        assertEquals(listOf("C1", "C2", "C3", "C4", "C5", null), leyenda)
        assertEquals(listOf("Damas", "Caballeros", "Niños"), leyenda(Casos.caso1.datos))
    }

    @Test
    fun `una categoria agregada despues de proyectar no sale por vender`() {
        val caso = Casos.caso1
        val datos = caso.datos.copy(
            categorias = caso.datos.categorias + Categoria(99, "Gorras", emptyList()),
            historial = caso.datos.historial.map { it.copy(lineas = it.lineas + LineaVendida(99, null, null)) },
        )

        assertEquals(filas(ver(caso, 6)), filas(ver(caso, 6, datos)))
        assertEquals(filas(ver(caso, 5)) + "Gorras | — | — | - | - | -", filas(ver(caso, 5, datos)))
        assertEquals("no tiene barra", 3, columnas(datos, caso.presupuesto).first().tramos.size)
    }

    @Test
    fun `un producto agregado despues de proyectar no sale por vender`() {
        val caso = Casos.caso2
        val datos = caso.datos.copy(
            categorias = caso.datos.categorias.map { if (it.nombre == "Bebidas") it.copy(productos = it.productos + Producto(99, "Te")) else it },
        )

        assertEquals(filas(ver(caso, 7)), filas(ver(caso, 7, datos)))
        assertTrue(">Te | — | — | - | -" in filas(ver(caso, 6, datos)))
    }

    @Test
    fun `si se elimina el ultimo vendido se compara con el que queda`() {
        val caso = Casos.caso1
        val sinMayo = caso.datos.copy(historial = caso.datos.historial.dropLast(1))

        assertEquals(Diferencia(160, "Abril"), ver(caso, 6, sinMayo).diferencia)
        assertEquals(listOf(1, 2, 3, 4, 6, 7, 8), columnas(sinMayo, caso.presupuesto).map { it.numero })
    }

    // Lo elegido y las frases

    @Test
    fun `sin elegir, o si ya no existe, es el primero por vender`() {
        val columnas = columnas(Casos.caso1.datos, Casos.caso1.presupuesto)

        assertEquals(6, elegida(columnas, null).numero)
        assertEquals(3, elegida(columnas, 3).numero)
        assertEquals(6, elegida(columnas, 99).numero)
        assertEquals("T7", elegida(columnas(Casos.caso2.datos, Casos.caso2.presupuesto), null).etiqueta)
    }

    @Test
    fun `cada barra se lee completa`() {
        val columnas = columnas(Casos.caso1.datos, Casos.caso1.presupuesto)

        assertEquals(Texto.Propio(R.string.detalle_barra_por_vender, listOf("Junio", "1\u00A0240 pares")), columnas[5].leida("pares"))
        assertEquals(Texto.Propio(R.string.detalle_barra_vendida, listOf("Mayo", "1\u00A0170 pares")), columnas[4].leida("pares"))
    }

    @Test
    fun `las frases siguen el tipo de periodo`() {
        val esperado = mapOf(
            "SEMANAL" to (R.string.detalle_cada_semana to R.string.detalle_toca_semana),
            "MENSUAL" to (R.string.detalle_cada_mes to R.string.detalle_toca_mes),
            "TRIMESTRAL" to (R.string.detalle_cada_trimestre to R.string.detalle_toca_trimestre),
            "ANUAL" to (R.string.detalle_cada_anio to R.string.detalle_toca_anio),
            "OTRO" to (R.string.detalle_cada_periodo to R.string.detalle_toca_periodo),
        )
        for ((tipo, frases) in esperado) assertEquals(tipo, frases, pregunta(tipo) to indicacion(tipo))
    }
}
