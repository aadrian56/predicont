package predicont.espoch.pantallas.comun

import java.math.BigDecimal
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Test
import predicont.espoch.Casos
import predicont.espoch.R

/** La tabla "Cómo se escriben los datos" de HU-21, fila por fila. */
class FormatoTest {

    private fun decimal(texto: String) = BigDecimal(texto)

    /** El espacio de los números es especial, porque no deja partirlos. Aquí se compara como uno normal. */
    private fun comprobar(esperado: String, escrito: String) = assertEquals(esperado, escrito.replace('\u00A0', ' '))

    @Test
    fun `los montos se escriben como en la web`() {
        comprobar("150 016,20", monto(decimal("150016.20")))
        comprobar("443,30", monto(decimal("443.30")))
        comprobar("0,00", monto(decimal("0.00")))
        comprobar("12 345 678 901 234,56", monto(decimal("12345678901234.56")))
        comprobar("150 016,20 USD", conMoneda(decimal("150016.20"), "USD"))
    }

    @Test
    fun `las unidades llevan la unidad de la empresa sin abreviar`() {
        comprobar("1 240 pares", unidades(1240, "pares"))
        comprobar("296 cajas de doce unidades", unidades(296, "cajas de doce unidades"))
        comprobar("0 pares", unidades(0, "pares"))
        comprobar("1 240", entero(1240))
        comprobar("-1 240", entero(-1240))
    }

    @Test
    fun `los porcentajes de la API conservan sus dos decimales`() {
        comprobar("10,56 %", porcentaje(decimal("10.56")))
        comprobar("0,00 %", porcentaje(decimal("0.00")))
        comprobar("-5,20 %", porcentaje(decimal("-5.20")))
    }

    @Test
    fun `si llegan mas decimales, la mitad sube como en la web`() {
        comprobar("2,35", monto(decimal("2.345")))
        comprobar("-2,35", monto(decimal("-2.345")))
        comprobar("98,77 %", porcentaje(decimal("98.765")))
    }

    @Test
    fun `el contado va sin decimales solo si es entero`() {
        comprobar("60 %", porcentajeCorto(decimal("60.00")))
        comprobar("62,50 %", porcentajeCorto(decimal("62.50")))
        comprobar("100 %", porcentajeCorto(decimal("100.00")))
        comprobar("0 %", porcentajeCorto(decimal("0.00")))
    }

    @Test
    fun `la parte del total se redondea a entero`() {
        comprobar("45 %", parteDelTotal(558, 1240))
        comprobar("13 %", parteDelTotal(125, 1000)) // 12,5 sube, como en Excel.
        comprobar("100 %", parteDelTotal(decimal("443.30"), decimal("443.30")))
        comprobar("0 %", parteDelTotal(0, 1240))
    }

    @Test
    fun `en una cuenta no se escriben los ceros que sobran`() {
        comprobar("760", hastaDecimales(decimal("760.00000000"), 4))
        comprobar("195,4667", hastaDecimales(decimal("195.46666667"), 4))
        comprobar("1 400", hastaDecimales(decimal("1400.00000000"), 2))
        comprobar("310,21", hastaDecimales(decimal("310.20952403"), 2))
        comprobar("12,5", hastaDecimales(decimal("12.5000"), 2))
        comprobar("0,13", hastaDecimales(decimal("0.125"), 2))
    }

    /** La web y la API escriben "−", que es más ancho que el guion. */
    @Test
    fun `en una cuenta el signo menos es el de la ecuacion`() {
        comprobar("−100", hastaDecimales(decimal("-100.00000000"), 4))
        comprobar("−1 234,5", hastaDecimales(decimal("-1234.5"), 2))
        // Lo que se redondea a 0 no lleva signo.
        comprobar("0", hastaDecimales(decimal("-0.00001"), 4))
        comprobar("0", hastaDecimales(decimal("0E-8"), 4))
    }

    /** Como la ecuación de la API, que se lee al lado: con todos sus decimales y sin separar los miles. */
    @Test
    fun `los coeficientes llevan siempre cuatro decimales`() {
        assertEquals("0,9907", conCuatroDecimales(Casos.caso1.proyeccion.r2))
        assertEquals("760,0000", conCuatroDecimales(Casos.caso1.proyeccion.a))
        assertEquals("80,0000", conCuatroDecimales(Casos.caso1.proyeccion.b))
        assertEquals("0,9581", conCuatroDecimales(Casos.caso2.proyeccion.r2))
        assertEquals("195,4667", conCuatroDecimales(Casos.caso2.proyeccion.a))
        assertEquals("14,3429", conCuatroDecimales(Casos.caso2.proyeccion.b))
        assertEquals("1234,5000", conCuatroDecimales(decimal("1234.5")))
        assertEquals("0,1235", conCuatroDecimales(decimal("0.12345")))
        assertEquals("−14,3429", conCuatroDecimales(decimal("-14.34285714")))
        // Lo que se redondea a 0 no lleva signo.
        assertEquals("0,0000", conCuatroDecimales(decimal("-0.00001")))
    }

    /** CP-06 y CP-14, tal como los entrega la API. */
    @Test
    fun `los casos de confiabilidad traen los valores del PLAN`() {
        val media = Casos.confiabilidadMedia.proyeccion
        val baja = Casos.confiabilidadBaja.proyeccion
        val constantes = Casos.ventasConstantes.proyeccion

        assertEquals("0,8705" to "MEDIA", conCuatroDecimales(media.r2) to media.confiabilidad)
        assertEquals("0,5814" to "BAJA", conCuatroDecimales(baja.r2) to baja.confiabilidad)
        assertEquals(null to "NO_APLICA", constantes.r2 to constantes.confiabilidad)
        assertEquals("0,0000", conCuatroDecimales(constantes.b))
        assertEquals(listOf(100L, 100L, 100L), constantes.periodos.map { it.unidades })
    }

    @Test
    fun `un dato que falta es una raya y nunca un cero`() {
        val escritos = listOf(
            monto(null), conMoneda(null, "USD"), unidades(null, "pares"), porcentaje(null), porcentajeCorto(null),
            parteDelTotal(null, decimal("10.00")), parteDelTotal(decimal("10.00"), null), parteDelTotal(0, 0),
            conCuatroDecimales(null),
        )

        assertEquals(setOf("—"), escritos.toSet())
    }

    @Test
    fun `un numero no se puede partir entre dos lineas`() {
        val escritos = listOf(
            monto(decimal("150016.20")), entero(1240), porcentaje(decimal("10.56")), hastaDecimales(decimal("1400"), 2),
        )
        for (escrito in escritos) assertFalse(escrito, ' ' in escrito)
        // La unidad y la moneda sí pueden bajar a otra línea.
        assertEquals(listOf("1\u00A0240", "pares"), unidades(1240, "pares").split(' '))
        assertEquals(listOf("150\u00A0016,20", "USD"), conMoneda(decimal("150016.20"), "USD").split(' '))
    }

    @Test
    fun `en las barras los periodos se abrevian`() {
        val cortas = mapOf(
            "Junio" to "Jun", "JUNIO" to "JUN", "Jun" to "Jun", "Enero 2027" to "Ene",
            "T7" to "T7", "T10" to "T10", "2027" to "2027",
            "Periodo 6" to "6", "Semana 09" to "09",
            // Las formas que el sistema no reconoce quedan como llegan.
            "Feria" to "Feria", "2026-12" to "2026-12", "Mayo de feria" to "Mayo de feria",
        )

        for ((etiqueta, corta) in cortas) assertEquals(etiqueta, corta, etiquetaCorta(etiqueta))
    }

    @Test
    fun `dentro de una frase solo los meses van en minuscula`() {
        val enFrase = mapOf(
            "Junio" to "junio", "JUNIO" to "junio", "Jun" to "jun", "Enero 2027" to "enero 2027",
            "T7" to "T7", "Periodo 6" to "Periodo 6", "Feria" to "Feria",
        )

        for ((etiqueta, frase) in enFrase) assertEquals(etiqueta, frase, etiquetaEnFrase(etiqueta))
    }

    @Test
    fun `la frase dice del primer al ultimo periodo, o el unico`() {
        assertEquals(
            Texto.Propio(R.string.se_espera_vender_varios, listOf("junio", "agosto")),
            seEsperaVender(listOf("Junio", "Julio", "Agosto")),
        )
        assertEquals(
            Texto.Propio(R.string.se_espera_vender_varios, listOf("T7", "T10")),
            seEsperaVender(listOf("T7", "T8", "T9", "T10")),
        )
        assertEquals(Texto.Propio(R.string.se_espera_vender_uno, listOf("julio")), seEsperaVender(listOf("Julio")))
        assertNull(seEsperaVender(emptyList()))
    }

    @Test
    fun `cada tipo de periodo tiene su nombre y el de su pestana`() {
        assertEquals(R.string.periodo_semanal to R.string.pestana_semana, nombres("SEMANAL"))
        assertEquals(R.string.periodo_mensual to R.string.pestana_mes, nombres("MENSUAL"))
        assertEquals(R.string.periodo_trimestral to R.string.pestana_trimestre, nombres("TRIMESTRAL"))
        assertEquals(R.string.periodo_anual to R.string.pestana_anio, nombres("ANUAL"))
        // Si la API agrega otro, una app ya instalada no lo confunde con uno de estos.
        assertEquals(R.string.pestana_periodo to R.string.pestana_periodo, nombres("QUINCENAL"))
    }

    private fun nombres(tipo: String) = nombreTipoPeriodo(tipo) to nombrePestana(tipo)
}
