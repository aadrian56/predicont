package predicont.espoch.pantallas.resumen

import java.math.BigDecimal
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test
import predicont.espoch.Casos
import predicont.espoch.R
import predicont.espoch.datos.remoto.Empresa
import predicont.espoch.datos.remoto.Presupuesto
import predicont.espoch.datos.remoto.Resumen
import predicont.espoch.pantallas.comun.Texto
import predicont.espoch.pantallas.comun.TextoConFlecha

/** Lo que se lee en la pestaña "Resumen", con los valores exactos de CP-11 y CP-12. */
class TextosResumenTest {

    private val resumen1 = Casos.caso1.resumen
    private val presupuesto1 = Casos.caso1.presupuesto

    /** Lo que no se indica es del Caso 1. */
    private fun textos(
        resumen: Resumen = resumen1,
        presupuesto: Presupuesto? = presupuesto1,
        empresa: Empresa = Casos.empresas[0],
        cargando: Boolean = false,
    ) = TextosResumen(empresa, resumen, presupuesto, cargando)

    private fun caso2() = textos(Casos.caso2.resumen, Casos.caso2.presupuesto, Casos.empresas[1])

    /** El espacio de los números es especial, porque no deja partirlos. Aquí se compara como uno normal. */
    private fun comprobar(esperado: String, escrito: String) = assertEquals(esperado, escrito.replace('\u00A0', ' '))

    private fun comprobar(esperados: List<String>, escritos: List<String>) =
        assertEquals(esperados, escritos.map { it.replace('\u00A0', ' ') })

    /** Porcentaje y monto de contado, y porcentaje y monto de crédito. */
    private fun TextosResumen.cobro() = listOf(contado.porcentaje, contado.monto, credito.porcentaje, credito.monto)

    /** Con su nombre solo el último, que lleva el porcentaje de descuento. */
    private fun TextosResumen.datos() =
        listOf(categoriaLider, precioPromedio, ventasBrutas) + (nombreDescuentos as Texto.Propio).datos + descuentos

    /** La forma completa del texto de abajo: el periodo y sus unidades. */
    private fun TextosResumen.debajo() = barras.map { "${it.abajo.first().periodo}: ${it.abajo.first().unidades}" }

    private fun conCrecimiento(valor: String?) =
        resumen1.copy(indicadores = resumen1.indicadores.copy(crecimientoVentasNetas = valor?.let(::BigDecimal)))

    private fun conContado(valor: String?) = presupuesto1.copy(porcentajeContado = valor?.let(::BigDecimal))

    // --- Casos 1 y 2 ---

    @Test
    fun `Caso 1 - el total y cuanto crece`() {
        val textos = textos()
        val crece = Texto.Propio(R.string.resumen_sube, listOf("agosto", "10,56\u00A0%", "junio"))

        assertEquals(Texto.Propio(R.string.se_espera_vender_varios, listOf("junio", "agosto")), textos.frase)
        comprobar("150 016,20 USD", textos.total)
        assertEquals(TextoConFlecha(crece, sube = true), textos.crecimiento)
    }

    @Test
    fun `Caso 1 - una barra por mes`() {
        val textos = textos()

        assertEquals(R.string.resumen_cada_mes, textos.pregunta)
        assertEquals(Texto.Propio(R.string.resumen_ventas_netas, listOf("USD")), textos.explicacion)
        assertEquals(listOf("47678.00", "49625.40", "52712.80").map(::BigDecimal), textos.barras.map { it.valor })
        comprobar(listOf("47 678,00", "49 625,40", "52 712,80"), textos.barras.map { it.arriba })
        comprobar(listOf("Junio: 1 240 pares", "Julio: 1 320 pares", "Agosto: 1 400 pares"), textos.debajo())
    }

    @Test
    fun `Caso 1 - el cobro y los cuatro datos`() {
        comprobar(listOf("60 %", "90 009,72 USD", "40 %", "60 006,48 USD"), textos().cobro())
        comprobar(listOf("Damas", "38,45 USD", "152 262,00 USD", "1,47 %", "2 245,80 USD"), textos().datos())
    }

    @Test
    fun `Caso 2 - el total y cuanto crece`() {
        val crece = Texto.Propio(R.string.resumen_sube, listOf("T10", "14,57\u00A0%", "T7"))

        assertEquals(Texto.Propio(R.string.se_espera_vender_varios, listOf("T7", "T10")), caso2().frase)
        comprobar("1 877,66 USD", caso2().total)
        assertEquals(TextoConFlecha(crece, sube = true), caso2().crecimiento)
    }

    @Test
    fun `Caso 2 - una barra por trimestre`() {
        assertEquals(R.string.resumen_cada_trimestre, caso2().pregunta)
        comprobar(listOf("443,30", "438,96", "487,50", "507,90"), caso2().barras.map { it.arriba })
        comprobar(
            listOf("T7: 296 unidades", "T8: 310 unidades", "T9: 325 unidades", "T10: 339 unidades"),
            caso2().debajo(),
        )
    }

    @Test
    fun `Caso 2 - el cobro y los cuatro datos`() {
        comprobar(listOf("70 %", "1 314,36 USD", "30 %", "563,30 USD"), caso2().cobro())
        comprobar(listOf("Snacks", "1,50 USD", "1 903,70 USD", "1,37 %", "26,04 USD"), caso2().datos())
    }

    // --- Lo que falta y los avisos ---

    @Test
    fun `CP-20 - sin un precio se ven las unidades y los montos son una raya`() {
        val sinPrecio = Casos.caso1SinPrecio.resumen
        val textos = textos(sinPrecio, Casos.caso1SinPrecio.presupuesto)

        assertEquals(Texto.DeLaApi("Falta el precio de Niños."), textos.falta)
        assertEquals("—", textos.total)
        assertEquals(TextoConFlecha(Texto.Propio(R.string.resumen_crecimiento, listOf("—"))), textos.crecimiento)
        assertEquals(listOf(null, null, null), textos.barras.map { it.valor })
        assertEquals(listOf("—", "—", "—"), textos.barras.map { it.arriba })
        comprobar(listOf("Junio: 1 240 pares", "Julio: 1 320 pares", "Agosto: 1 400 pares"), textos.debajo())
        assertEquals(listOf("—", "—", "—", "—"), textos.cobro())
        assertEquals(listOf("—", "—", "—", "—", "—"), textos.datos())
    }

    @Test
    fun `CP-20 - sin un precio los porcentajes de contado y credito se siguen viendo`() {
        comprobar(listOf("60 %", "—", "40 %", "—"), textos(Casos.caso1SinPrecio.resumen).cobro())
    }

    @Test
    fun `CP-34 - avisa que falta recalcular solo si hace falta, y junto con lo que diga la API`() {
        val pendiente = Texto.Propio(R.string.resumen_pendiente)

        assertNull(textos().pendiente)
        assertNull(textos().falta)
        assertEquals(pendiente, textos(resumen1.copy(pendienteRecalculo = true)).pendiente)

        val losDos = textos(Casos.caso1SinPrecio.resumen.copy(pendienteRecalculo = true))
        assertEquals(pendiente, losDos.pendiente)
        assertEquals(Texto.DeLaApi("Falta el precio de Niños."), losDos.falta)
    }

    @Test
    fun `sin el porcentaje de contado falta todo el cobro y nada mas`() {
        val mensaje = "Falta registrar el porcentaje de contado."
        val resumen = resumen1.copy(
            mensaje = mensaje,
            totales = resumen1.totales.copy(contado = null, credito = null),
        )
        val textos = textos(resumen, conContado(null))

        assertEquals(Texto.DeLaApi(mensaje), textos.falta)
        assertEquals(listOf("—", "—", "—", "—"), textos.cobro())
        assertEquals(listOf(null, null), listOf(textos.contado.parte, textos.credito.parte))
        assertEquals(textos().total, textos.total)
        assertEquals(textos().datos(), textos.datos())
    }

    @Test
    fun `sin el presupuesto solo faltan los dos porcentajes, y en blanco mientras puede llegar`() {
        comprobar(listOf("—", "90 009,72 USD", "—", "60 006,48 USD"), textos(presupuesto = null).cobro())
        comprobar(listOf("", "90 009,72 USD", "", "60 006,48 USD"), textos(presupuesto = null, cargando = true).cobro())
        // Al volver a consultar se sigue viendo el que ya había llegado.
        comprobar(listOf("60 %", "90 009,72 USD", "40 %", "60 006,48 USD"), textos(cargando = true).cobro())
    }

    // --- Cada texto en sus otras formas ---

    @Test
    fun `el crecimiento cuando baja, cuando es igual y cuando falta`() {
        val baja = Texto.Propio(R.string.resumen_baja, listOf("agosto", "5,20\u00A0%", "junio"))
        val igual = Texto.Propio(R.string.resumen_igual, listOf("agosto", "junio"))
        val falta = Texto.Propio(R.string.resumen_crecimiento, listOf("—"))

        assertEquals(TextoConFlecha(baja, sube = false), textos(conCrecimiento("-5.20")).crecimiento)
        assertEquals(TextoConFlecha(igual), textos(conCrecimiento("0.00")).crecimiento)
        assertEquals(TextoConFlecha(falta), textos(conCrecimiento(null)).crecimiento)
    }

    @Test
    fun `con un solo periodo no hay linea de crecimiento`() {
        val unSolo = conCrecimiento(null).copy(periodos = resumen1.periodos.take(1))

        assertEquals(Texto.Propio(R.string.se_espera_vender_uno, listOf("junio")), textos(unSolo).frase)
        assertNull(textos(unSolo).crecimiento)
    }

    @Test
    fun `el credito es lo que le falta al contado para llegar a 100`() {
        fun porcentajes(contado: String) = textos(presupuesto = conContado(contado)).run {
            assertEquals(0, contado.toBigDecimal().compareTo(this.contado.parte))
            assertEquals(0, BigDecimal(100).compareTo(this.contado.parte!! + credito.parte!!))
            listOf(this.contado.porcentaje, credito.porcentaje)
        }

        comprobar(listOf("62,50 %", "37,50 %"), porcentajes("62.50"))
        comprobar(listOf("100 %", "0 %"), porcentajes("100.00"))
        comprobar(listOf("0 %", "100 %"), porcentajes("0.00"))
    }

    @Test
    fun `la pregunta depende del tipo de periodo`() {
        val preguntas = mapOf(
            "SEMANAL" to R.string.resumen_cada_semana,
            "MENSUAL" to R.string.resumen_cada_mes,
            "TRIMESTRAL" to R.string.resumen_cada_trimestre,
            "ANUAL" to R.string.resumen_cada_anio,
            // Uno que esta versión no conoce.
            "QUINCENAL" to R.string.resumen_cada_periodo,
        )

        for ((tipo, pregunta) in preguntas) {
            assertEquals(tipo, pregunta, textos(empresa = Casos.empresas[0].copy(tipoPeriodo = tipo)).pregunta)
        }
    }

    @Test
    fun `debajo de una barra hay cuatro formas, de la mas completa a la mas angosta`() {
        val junio = textos().barras.first().abajo.map { it.periodo to it.unidades.replace('\u00A0', ' ') }

        assertEquals(
            listOf(
                "Junio" to "1 240 pares", "Jun" to "1 240 pares",
                "Junio" to "1 240\npares", "Jun" to "1 240\npares",
            ),
            junio,
        )
    }

    @Test
    fun `el lector de pantalla dice el monto y las unidades de cada barra`() {
        comprobar(
            "Junio: 47 678,00 USD, 1 240 pares. Julio: 49 625,40 USD, 1 320 pares. Agosto: 52 712,80 USD, 1 400 pares.",
            textos().descripcionBarras,
        )
        // Una raya no se entiende al escucharla: sin monto dice solo las unidades.
        comprobar(
            "Junio: 1 240 pares. Julio: 1 320 pares. Agosto: 1 400 pares.",
            textos(Casos.caso1SinPrecio.resumen).descripcionBarras,
        )
    }
}
