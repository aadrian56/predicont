package predicont.espoch.pantallas.empresas

import java.math.BigDecimal
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test
import predicont.espoch.Casos
import predicont.espoch.R
import predicont.espoch.datos.remoto.Resumen
import predicont.espoch.pantallas.comun.Texto
import predicont.espoch.pantallas.comun.TextoConFlecha
import predicont.espoch.pantallas.comun.conMoneda
import predicont.espoch.pantallas.comun.seEsperaVender

/** Lo que dice la tarjeta de una empresa en "Mis empresas". */
class TarjetaTest {

    private fun frase(resumen: Resumen) = seEsperaVender(resumen.periodos.map { it.etiqueta })

    private fun crece(cuanto: String) = TextoConFlecha(Texto.Propio(R.string.empresas_crece, listOf(cuanto)), sube = true)

    private fun conCrecimiento(valor: String?): Resumen {
        val resumen = Casos.caso1.resumen
        return resumen.copy(indicadores = resumen.indicadores.copy(crecimientoVentasNetas = valor?.let(::BigDecimal)))
    }

    @Test
    fun `Caso 1`() {
        val resumen = Casos.caso1.resumen

        assertEquals(Texto.Propio(R.string.se_espera_vender_varios, listOf("junio", "agosto")), frase(resumen))
        assertEquals("150\u00A0016,20 USD", conMoneda(resumen.totales.ventasNetas, "USD"))
        assertEquals(crece("10,56\u00A0%"), ultimaLinea(resumen))
    }

    @Test
    fun `Caso 2`() {
        val resumen = Casos.caso2.resumen

        assertEquals(Texto.Propio(R.string.se_espera_vender_varios, listOf("T7", "T10")), frase(resumen))
        assertEquals("1\u00A0877,66 USD", conMoneda(resumen.totales.ventasNetas, "USD"))
        assertEquals(crece("14,57\u00A0%"), ultimaLinea(resumen))
    }

    @Test
    fun `si baja se escribe sin el signo menos`() {
        val esperada = TextoConFlecha(Texto.Propio(R.string.empresas_baja, listOf("5,20\u00A0%")), sube = false)

        assertEquals(esperada, ultimaLinea(conCrecimiento("-5.20")))
    }

    @Test
    fun `si no cambia dice Igual`() {
        assertEquals(TextoConFlecha(Texto.Propio(R.string.empresas_igual)), ultimaLinea(conCrecimiento("0.00")))
    }

    @Test
    fun `sin crecimiento va un guion y nunca un 0`() {
        val esperada = TextoConFlecha(Texto.Propio(R.string.empresas_crecimiento, listOf("—")))

        assertEquals(esperada, ultimaLinea(conCrecimiento(null)))
    }

    @Test
    fun `con un solo periodo no hay linea de crecimiento`() {
        val resumen = conCrecimiento(null).copy(periodos = Casos.caso1.resumen.periodos.take(1))

        assertEquals(Texto.Propio(R.string.se_espera_vender_uno, listOf("junio")), frase(resumen))
        assertNull(ultimaLinea(resumen))
    }

    @Test
    fun `sin montos dice lo que falta aunque haya un solo periodo`() {
        val resumen = Casos.caso1SinPrecio.resumen
        val esperada = TextoConFlecha(Texto.DeLaApi("Falta el precio de Niños."))

        assertEquals("—", conMoneda(resumen.totales.ventasNetas, "USD"))
        assertEquals(esperada, ultimaLinea(resumen))
        assertEquals(esperada, ultimaLinea(resumen.copy(periodos = resumen.periodos.take(1))))
    }

    @Test
    fun `si solo falta el porcentaje de contado la tarjeta no cambia`() {
        val resumen = Casos.caso1.resumen.copy(mensaje = "Falta el porcentaje de contado.")

        assertEquals(ultimaLinea(Casos.caso1.resumen), ultimaLinea(resumen))
    }

    @Test
    fun `las iniciales son las de las dos primeras palabras`() {
        val esperadas = mapOf(
            "Calzados Andinos" to "CA",
            "Distribuidora" to "D",
            "ferretería sol del sur" to "FS",
            "Caso 1 - Calzados Andinos" to "C1",
            "Uno  - dos" to "UD",
            "«Óptica» Luz" to "ÓL",
            "—" to "",
        )

        assertEquals(esperadas, esperadas.mapValues { (nombre, _) -> iniciales(nombre) })
    }
}
