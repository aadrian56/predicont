package predicont.espoch.pantallas.comun

import java.math.BigDecimal
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import predicont.espoch.Caso
import predicont.espoch.Casos
import predicont.espoch.R
import predicont.espoch.datos.remoto.DatosEmpresa
import predicont.espoch.datos.remoto.LineaVendida

/** Lo vendido y lo que está por vender, con las tablas de valores de HU-23, sección 1. */
class PeriodosTest {

    private fun decimal(texto: String) = BigDecimal(texto)

    private fun vendidos(caso: Caso, datos: DatosEmpresa = caso.datos) =
        yaVendidos(datos, caso.presupuesto).map { it.etiqueta }

    /** Las de todos los periodos: primero los vendidos y después los que están por vender. */
    private fun unidades(caso: Caso, nombre: String): List<Long?> {
        val (categoria, producto) = caso.buscar(nombre)
        return yaVendidos(caso.datos, caso.presupuesto).map { it.unidadesDe(categoria, producto) } +
            caso.presupuesto.periodos.map { it.unidadesDe(categoria, producto) }
    }

    private fun lista(vararg unidades: Long): List<Long?> = unidades.toList()

    /** Las unidades y las ventas brutas de todos los periodos por vender. */
    private fun porVender(caso: Caso, nombre: String): Pair<Long, BigDecimal> {
        val (categoria, producto) = caso.buscar(nombre)
        val periodos = caso.presupuesto.periodos
        return periodos.sumOf { checkNotNull(it.unidadesDe(categoria, producto)) } to
            periodos.sumOf { checkNotNull(it.ventasBrutasDe(categoria, producto)) }
    }

    @Test
    fun `lo registrado antes de proyectar ya se vendio`() {
        assertEquals(listOf("Enero", "Febrero", "Marzo", "Abril", "Mayo"), vendidos(Casos.caso1))
        assertEquals(listOf("T1", "T2", "T3", "T4", "T5", "T6"), vendidos(Casos.caso2))
    }

    /** CP-34 */
    @Test
    fun `lo registrado despues de proyectar sale una sola vez, por vender`() {
        val caso = Casos.caso1ConJunio

        assertEquals("Junio" to 1250L, caso.datos.historial.last().let { it.etiqueta to it.totalUnidades })
        assertEquals(listOf("Enero", "Febrero", "Marzo", "Abril", "Mayo"), vendidos(caso))
        assertEquals(listOf("Junio", "Julio", "Agosto"), caso.presupuesto.periodos.map { it.etiqueta })
        assertEquals(1240L, caso.presupuesto.periodos.first().unidadesDe(null, null))
        assertTrue(caso.resumen.pendienteRecalculo)
    }

    @Test
    fun `si se elimina un periodo quedan los demas`() {
        val datos = Casos.caso1.datos

        val sinMayo = datos.copy(historial = datos.historial.dropLast(1))
        assertEquals(listOf("Enero", "Febrero", "Marzo", "Abril"), vendidos(Casos.caso1, sinMayo))

        val sinNinguno = datos.copy(historial = emptyList())
        assertEquals(emptyList<String>(), vendidos(Casos.caso1, sinNinguno))
    }

    @Test
    fun `las unidades de cada periodo del Caso 1`() {
        val caso = Casos.caso1

        assertEquals(lista(850, 920, 980, 1080, 1170, 1240, 1320, 1400), unidades(caso, "Todo"))
        assertEquals(lista(383, 414, 441, 486, 527, 558, 594, 630), unidades(caso, "Damas"))
        assertEquals(lista(298, 322, 343, 378, 410, 434, 462, 490), unidades(caso, "Caballeros"))
        assertEquals(lista(169, 184, 196, 216, 233, 248, 264, 280), unidades(caso, "Niños"))
    }

    @Test
    fun `las unidades de cada periodo del Caso 2, por categoria y por producto`() {
        val caso = Casos.caso2

        assertEquals(lista(210, 230, 228, 255, 270, 281, 296, 310, 325, 339), unidades(caso, "Todo"))
        assertEquals(lista(126, 138, 137, 153, 162, 169, 178, 186, 195, 204), unidades(caso, "Bebidas"))
        assertEquals(lista(84, 92, 91, 102, 108, 112, 118, 124, 130, 136), unidades(caso, "Jugo"))
        assertEquals(lista(42, 46, 46, 51, 54, 57, 60, 62, 65, 68), unidades(caso, "Agua"))
        assertEquals(lista(84, 92, 91, 102, 108, 112, 118, 124, 130, 135), unidades(caso, "Snacks"))
    }

    @Test
    fun `lo que se vendera en total en el Caso 1, en unidades y en dinero`() {
        val caso = Casos.caso1

        assertEquals(3960L to decimal("152262.00"), porVender(caso, "Todo"))
        assertEquals(1782L to decimal("67716.00"), porVender(caso, "Damas"))
        assertEquals(1386L to decimal("62370.00"), porVender(caso, "Caballeros"))
        assertEquals(792L to decimal("22176.00"), porVender(caso, "Niños"))
    }

    @Test
    fun `lo que se vendera en total en el Caso 2, en unidades y en dinero`() {
        val caso = Casos.caso2

        assertEquals(1270L to decimal("1903.70"), porVender(caso, "Todo"))
        assertEquals(763L to decimal("839.00"), porVender(caso, "Bebidas"))
        assertEquals(508L to decimal("635.00"), porVender(caso, "Jugo"))
        assertEquals(255L to decimal("204.00"), porVender(caso, "Agua"))
        assertEquals(507L to decimal("1064.70"), porVender(caso, "Snacks"))
    }

    /** CP-20 */
    @Test
    fun `sin un precio hay unidades pero no ventas brutas`() {
        val caso = Casos.caso1SinPrecio
        val junio = caso.presupuesto.periodos.first()

        for ((nombre, unidades) in listOf("Todo" to 1240L, "Damas" to 558L, "Niños" to 248L)) {
            val (categoria, producto) = caso.buscar(nombre)
            assertEquals(nombre, unidades, junio.unidadesDe(categoria, producto))
            assertNull(nombre, junio.ventasBrutasDe(categoria, producto))
        }
    }

    @Test
    fun `si a un producto le falta el monto, a su categoria tambien`() {
        val caso = Casos.caso2
        val t7 = caso.presupuesto.periodos.first()
        val sinAgua = t7.copy(lineas = t7.lineas.map { if (it.producto == "Agua") it.copy(ventasBrutas = null) else it })
        val (bebidas, jugo) = caso.buscar("Jugo")

        assertNull(sinAgua.ventasBrutasDe(bebidas, null))
        assertEquals(decimal("147.50"), sinAgua.ventasBrutasDe(bebidas, jugo))
    }

    @Test
    fun `el descuento sigue la misma regla que las ventas brutas`() {
        val caso = Casos.caso2
        val t7 = caso.presupuesto.periodos.first()
        val (bebidas, jugo) = caso.buscar("Jugo")
        fun con(jugo: String?, agua: String?) = t7.copy(
            lineas = t7.lineas.map {
                when (it.producto) {
                    "Jugo" -> it.copy(descuento = jugo?.let(::decimal))
                    "Agua" -> it.copy(descuento = agua?.let(::decimal))
                    else -> it
                }
            },
        )

        assertEquals(decimal("17.15"), con("14.75", "2.40").descuentoDe(bebidas, null))
        assertEquals(decimal("14.75"), con("14.75", "2.40").descuentoDe(bebidas, jugo))
        assertEquals(t7.total.descuento, t7.descuentoDe(null, null))
        assertNull(con("14.75", null).descuentoDe(bebidas, null))
        assertNull(t7.descuentoDe(99, null))
    }

    /** CP-17 */
    @Test
    fun `sin reparto solo hay total`() {
        val caso = Casos.sinReparto
        val m6 = caso.presupuesto.periodos.first()
        val (a, _) = caso.buscar("A")

        assertEquals(0L, m6.unidadesDe(null, null))
        assertNull(m6.unidadesDe(a, null))
        assertNull(m6.ventasBrutasDe(a, null))
    }

    /** Así llega lo que se agrega después: en los periodos que ya estaban registrados no tiene unidades. */
    @Test
    fun `una categoria o un producto sin datos no es un 0`() {
        val nuevo = 99L
        val enero = Casos.caso1.datos.historial.first()
        assertNull(enero.unidadesDe(nuevo, null))
        assertNull(enero.copy(lineas = enero.lineas + LineaVendida(nuevo, null, null)).unidadesDe(nuevo, null))

        val (bebidas, _) = Casos.caso2.buscar("Bebidas")
        val t1 = Casos.caso2.datos.historial.first()
        val conOtro = t1.copy(lineas = t1.lineas + LineaVendida(checkNotNull(bebidas), nuevo, null))
        assertNull(conOtro.unidadesDe(bebidas, nuevo))
        assertEquals("se suman los demás", 126L, conOtro.unidadesDe(bebidas, null))
    }

    @Test
    fun `la diferencia dice si se vendera mas, menos o igual`() {
        val mas = R.string.diferencia_mas
        val menos = R.string.diferencia_menos

        assertEquals(Texto.Propio(mas, listOf("70", "mayo")), diferencia(1240, 1170, "Mayo")?.texto)
        assertEquals(Texto.Propio(mas, listOf("15", "T6")), diferencia(296, 281, "T6")?.texto)
        assertEquals(Texto.Propio(mas, listOf("1\u00A0200", "enero 2027")), diferencia(1500, 300, "Enero 2027")?.texto)
        // CP-05 y CP-14
        assertEquals(Texto.Propio(menos, listOf("100", "M5")), diferencia(0, 100, "M5")?.texto)
        assertEquals(Texto.Propio(R.string.diferencia_igual, listOf("M5")), diferencia(100, 100, "M5")?.texto)
    }

    /** De ahí sale la forma corta de la pestaña del detalle: "+6". */
    @Test
    fun `la cantidad lleva su signo`() {
        assertEquals(listOf(70L, -100L, 0L), listOf(1240L to 1170L, 0L to 100L, 100L to 100L).map { (porVender, vendido) ->
            diferencia(porVender, vendido, "M5")?.cantidad
        })
    }

    @Test
    fun `sin uno de los dos datos no hay diferencia`() {
        assertNull(diferencia(null, 1170, "Mayo"))
        assertNull(diferencia(1240, null, "Mayo"))
    }
}
