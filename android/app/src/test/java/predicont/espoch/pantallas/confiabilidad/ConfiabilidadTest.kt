package predicont.espoch.pantallas.confiabilidad

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import predicont.espoch.Casos
import predicont.espoch.Textos
import predicont.espoch.datos.remoto.PeriodoTendencia
import predicont.espoch.datos.remoto.Proyeccion

/** Lo que se lee en "Confiabilidad". Compara las frases completas, tal como salen en la pantalla. */
class ConfiabilidadTest {

    private val caso1 = Casos.caso1.proyeccion
    private val caso2 = Casos.caso2.proyeccion
    private val media = Casos.confiabilidadMedia.proyeccion
    private val baja = Casos.confiabilidadBaja.proyeccion

    private fun leer(proyeccion: Proyeccion, tipo: String = "MENSUAL"): Confiabilidad = confiabilidad(tipo, proyeccion)

    private fun Confiabilidad.razonesLeidas() =
        razones.flatMap { listOf(Textos.leer(it.titulo), Textos.leer(it.detalle)) }

    private fun porcentaje(r2: String, nivel: Nivel) = porcentajeR2(r2.toBigDecimal(), nivel).replace('\u00A0', ' ')

    /** Periodos con lo vendido y lo que marcaba la tendencia. */
    private fun periodos(vararg valores: Pair<Long, Long>) = valores.mapIndexed { i, (unidades, tendencia) ->
        PeriodoTendencia(i + 1, "T${i + 1}", unidades, tendencia)
    }

    private fun comparar(periodo: PeriodoTendencia, unidad: String) =
        comparacion(periodo, unidad).let { listOf(it.vendido, it.tendencia, it.diferencia).map(Textos::leer) }

    // El nivel (CP-01, CP-02 y CP-06)

    @Test
    fun `una confiabilidad alta se explica con sus razones`() {
        val trimestral = leer(caso2, "TRIMESTRAL")

        assertEquals(Nivel.ALTA, trimestral.nivel)
        assertEquals("96 %", trimestral.porcentaje?.replace('\u00A0', ' '))
        assertEquals("¿Por qué es alta?", trimestral.porQue?.let(Textos::leer))
        assertEquals(
            listOf(
                "Las ventas van casi sobre la línea",
                "El 96 % de sus cambios sigue la tendencia. Desde 90 % es alta.",
                "Se calculó con 6 trimestres de ventas",
                "Con más trimestres, será más firme.",
            ),
            trimestral.razonesLeidas(),
        )
        assertNull(trimestral.aviso)
        assertEquals("99 %", leer(caso1).porcentaje?.replace('\u00A0', ' '))
        assertEquals("Se calculó con 5 meses de ventas", leer(caso1).razonesLeidas()[2])
    }

    @Test
    fun `una confiabilidad media o baja cambia el titulo y la primera razon`() {
        assertEquals("¿Por qué es media?", leer(media).porQue?.let(Textos::leer))
        assertEquals(
            listOf(
                "Las ventas siguen la línea, con algunas variaciones",
                "El 87 % de sus cambios sigue la tendencia. De 70 a 90 % es media.",
            ),
            leer(media).razonesLeidas().take(2),
        )
        assertEquals("¿Por qué es baja?", leer(baja).porQue?.let(Textos::leer))
        assertEquals(
            listOf(
                "Las ventas se alejan mucho de la línea",
                "El 58 % de sus cambios sigue la tendencia. Menos de 70 % es baja.",
            ),
            leer(baja).razonesLeidas().take(2),
        )
    }

    @Test
    fun `cada nivel lleva su nombre, su consejo y su signo`() {
        fun textos(nivel: Nivel) = listOf(nivel.nombre, nivel.consejo).map { Textos.leer(it) }

        assertEquals(listOf("Alta", "Buena guía para planificar."), textos(Nivel.ALTA))
        assertEquals(listOf("Media", "Úsala como referencia."), textos(Nivel.MEDIA))
        assertEquals(listOf("Baja", "Úsala con cuidado: conviene revisar el historial."), textos(Nivel.BAJA))
        // El visto verde es solo de la alta.
        assertEquals(listOf(Signo.VISTO, Signo.NEUTRO, Signo.AVISO), Nivel.entries.map { it.signo })
    }

    @Test
    fun `el nivel es siempre el de la API`() {
        // La app no lo clasifica: aunque el R² diga otra cosa, manda lo que llega.
        assertEquals(Nivel.MEDIA, leer(caso1.copy(confiabilidad = "MEDIA")).nivel)
        assertEquals(Nivel.BAJA, leer(caso1.copy(confiabilidad = "BAJA")).nivel)
    }

    // El porcentaje

    @Test
    fun `el porcentaje va sin decimales`() {
        assertEquals("99 %", porcentaje("0.990712", Nivel.ALTA))
        assertEquals("87 %", porcentaje("0.870482", Nivel.MEDIA))
        assertEquals("58 %", porcentaje("0.581395", Nivel.BAJA))
        assertEquals("90 %", porcentaje("0.900000", Nivel.ALTA))
        assertEquals("70 %", porcentaje("0.700000", Nivel.MEDIA))
        assertEquals("100 %", porcentaje("1.000000", Nivel.ALTA))
        assertEquals("0 %", porcentaje("0.000000", Nivel.BAJA))
    }

    @Test
    fun `si el redondeo cae en otra zona lleva los decimales que hagan falta`() {
        assertEquals("89,96 %", porcentaje("0.899600", Nivel.MEDIA))
        assertEquals("89,90 %", porcentaje("0.899000", Nivel.MEDIA))
        assertEquals("69,96 %", porcentaje("0.699600", Nivel.BAJA))
        assertEquals("89,996 %", porcentaje("0.899960", Nivel.MEDIA))
        assertEquals("89,9999 %", porcentaje("0.899999", Nivel.MEDIA))
        // La API redondeó a 6 decimales después de clasificar: ya no hay más decimales que mostrar.
        assertEquals("90 %", porcentaje("0.900000", Nivel.MEDIA))
    }

    @Test
    fun `la razon escribe el mismo porcentaje que el medidor`() {
        val casiAlta = leer(media.copy(r2 = "0.899600".toBigDecimal()))

        assertEquals("89,96 %", casiAlta.porcentaje?.replace('\u00A0', ' '))
        assertEquals(
            "El 89,96 % de sus cambios sigue la tendencia. De 70 a 90 % es media.",
            casiAlta.razonesLeidas()[1],
        )
    }

    // Sin R²

    @Test
    fun `si no aplica se lee el motivo y no hay medidor`() {
        for (caso in listOf(Casos.ventasConstantes, Casos.sinReparto)) {
            val resultado = leer(caso.proyeccion)

            assertNull(resultado.nivel)
            assertNull(resultado.porcentaje)
            assertNull(resultado.porQue)
            assertTrue(resultado.razones.isEmpty())
            assertEquals(
                "Todas las ventas son iguales, así que no hay variación que medir.",
                resultado.aviso?.let(Textos::leer),
            )
        }
    }

    @Test
    fun `sin la confiabilidad calculada se lee una raya y el aviso`() {
        val sinCalcular = caso1.copy(r2 = null, confiabilidad = null)
        // Un nivel que esta versión no conozca se ve igual, y no cierra la app.
        for (proyeccion in listOf(sinCalcular, caso1.copy(confiabilidad = "OTRA"), sinCalcular.copy(confiabilidad = "ALTA"))) {
            val resultado = leer(proyeccion)

            assertNull(resultado.nivel)
            assertEquals("—", resultado.porcentaje)
            assertNull(resultado.porQue)
            assertTrue(resultado.razones.isEmpty())
            assertEquals(
                "Todavía no está calculada. Saldrá cuando se proyecte otra vez en la web.",
                resultado.aviso?.let(Textos::leer),
            )
        }
    }

    // Lo vendido y la tendencia (CP-31)

    @Test
    fun `se abre en el periodo que mas se alejo`() {
        assertEquals(3, masAlejado(caso1.tendencia)?.numero)
        assertEquals(3, masAlejado(caso2.tendencia)?.numero)
        // Cuenta igual hacia arriba que hacia abajo y, si hay empate, va el primero.
        assertEquals(2, masAlejado(periodos(10L to 10L, 10L to 15L, 20L to 15L))?.numero)
        assertEquals(1, masAlejado(periodos(5L to 5L, 6L to 6L))?.numero)
        assertNull(masAlejado(emptyList()))
    }

    @Test
    fun `cada periodo se compara con lo que marcaba la tendencia`() {
        assertEquals(
            listOf("Marzo: 980 pares", "La tendencia marcaba 1 000.", "20 menos"),
            comparar(caso1.tendencia[2], "pares"),
        )
        assertEquals(listOf(840L, 920L, 1000L, 1080L, 1160L), caso1.tendencia.map { it.tendencia })
        assertEquals(
            listOf("10 más", "Igual", "20 menos", "Igual", "10 más"),
            caso1.tendencia.map { comparar(it, "pares")[2] },
        )

        assertEquals(
            listOf("T3: 228 unidades", "La tendencia marcaba 238.", "10 menos"),
            comparar(caso2.tendencia[2], "unidades"),
        )
        assertEquals(listOf(210L, 224L, 238L, 253L, 267L, 282L), caso2.tendencia.map { it.tendencia })
        assertEquals(
            listOf("Igual", "6 más", "10 menos", "2 más", "3 más", "1 menos"),
            caso2.tendencia.map { comparar(it, "unidades")[2] },
        )
    }

    @Test
    fun `igual no sube ni baja`() {
        // De esto sale el color: verde si sube, rojo si baja y neutro si es igual, como en las otras pestañas.
        assertEquals(
            listOf("10 más" to true, "Igual" to null, "20 menos" to false, "Igual" to null, "10 más" to true),
            caso1.tendencia.map { comparacion(it, "pares") }.map { Textos.leer(it.diferencia) to it.sube },
        )
    }

    @Test
    fun `una tendencia negativa lleva el signo de la ecuacion`() {
        assertEquals(
            listOf("T1: 0 cajas", "La tendencia marcaba −20.", "20 más"),
            comparar(periodos(0L to -20L).first(), "cajas"),
        )
    }

    // El dibujo

    @Test
    fun `la mas alta llena el alto y todas empiezan en 0`() {
        val escala = escala(caso1.tendencia)

        assertEquals(1f, escala.altura(1170), 0f)
        assertEquals(0f, escala.altura(0), 0f)
        // La tendencia también cuenta, si es la que llega más arriba.
        assertEquals(1f, escala(periodos(5L to 10L)).altura(10), 0f)
        assertEquals(0.5f, escala(periodos(5L to 10L)).altura(5), 0f)
    }

    @Test
    fun `con una tendencia negativa la base baja y el 0 queda mas arriba`() {
        val escala = escala(periodos(0L to -20L, 0L to 0L, 0L to 20L, 0L to 40L, 100L to 60L))

        assertEquals(0f, escala.altura(-20), 0f)
        assertEquals(1 / 6f, escala.altura(0), 0.0001f)
        assertEquals(1f, escala.altura(100), 0f)
    }

    @Test
    fun `sin nada que dibujar la escala no falla`() {
        for (tendencia in listOf(emptyList(), periodos(0L to 0L), periodos(0L to 0L, 0L to 0L))) {
            assertEquals(0f, escala(tendencia).altura(0), 0f)
        }
        assertEquals(1f, escala(periodos(7L to 7L)).altura(7), 0f)
    }

    // "Ver cómo se calculó"

    private fun Calculo.leido() = listOf(Textos.leer(r2), ecuacion, Textos.leer(b), Textos.leer(a)) +
        sumas.map { "${Textos.leer(it.nombre)} ${it.valor.replace('\u00A0', ' ')}" }

    @Test
    fun `el calculo lleva los mismos valores que la web`() {
        assertEquals(
            listOf(
                "R² = 0,9907", "Y = 760,0000 + 80,0000X", "b = 80,0000", "a = 760,0000",
                "n 5", "ΣX 15", "ΣY 5 000", "ΣX² 55", "ΣXY 15 800",
            ),
            calculo(caso1).leido(),
        )
        assertEquals(
            listOf(
                "R² = 0,9581", "Y = 195,4667 + 14,3429X", "b = 14,3429", "a = 195,4667",
                "n 6", "ΣX 21", "ΣY 1 474", "ΣX² 91", "ΣXY 5 410",
            ),
            calculo(caso2).leido(),
        )
        assertEquals("R² = 0,8705", calculo(media).leido()[0])
        assertEquals("R² = 0,5814", calculo(baja).leido()[0])
    }

    @Test
    fun `el calculo dice desde que R2 es alta y media`() {
        val esperado = "Coeficiente R² (es Alta desde 0,90 y Media desde 0,70)"

        // También se lee si no hay R².
        for (proyeccion in listOf(caso1, Casos.ventasConstantes.proyeccion)) {
            assertEquals(esperado, Textos.leer(calculo(proyeccion).queEsR2))
        }
    }

    @Test
    fun `sin R2 el calculo conserva los demas valores`() {
        val constantes = calculo(Casos.ventasConstantes.proyeccion).leido()
        assertEquals(listOf("No aplica", "Y = 100,0000 + 0,0000X", "b = 0,0000", "a = 100,0000"), constantes.take(4))

        val sinCalcular = calculo(caso1.copy(r2 = null, confiabilidad = null)).leido()
        assertEquals("—", sinCalcular[0])
        assertEquals(calculo(caso1).leido().drop(1), sinCalcular.drop(1))
    }

    @Test
    fun `si las ventas bajan b lleva el signo menos`() {
        assertEquals("b = −14,3429", Textos.leer(calculo(caso2.copy(b = "-14.34285714".toBigDecimal())).b))
    }

    // "¿Qué significa cada nivel?"

    @Test
    fun `cada nivel dice desde donde va y que significa`() {
        assertEquals(
            listOf(
                Nivel.ALTA to listOf("Alta: desde 90 %", "Las ventas siguen una tendencia clara."),
                Nivel.MEDIA to listOf("Media: de 70 a 90 %", "Siguen la tendencia, con algunas variaciones."),
                Nivel.BAJA to listOf("Baja: menos de 70 %", "Cambian mucho de un trimestre a otro. Úsala con cuidado."),
            ),
            queSignifica("TRIMESTRAL").map { significado ->
                significado.nivel to
                    listOf(significado.titulo, significado.detalle).map { Textos.leer(it).replace('\u00A0', ' ') }
            },
        )
    }

    // Según el tipo de periodo

    @Test
    fun `los textos nombran el tipo de periodo de la empresa`() {
        fun textos(tipo: String) = leer(caso2, tipo).razonesLeidas().drop(2) + Textos.leer(queSignifica(tipo).last().detalle)

        val esperados = mapOf(
            "SEMANAL" to ("semanas" to "de una semana a otra"),
            "MENSUAL" to ("meses" to "de un mes a otro"),
            "TRIMESTRAL" to ("trimestres" to "de un trimestre a otro"),
            "ANUAL" to ("años" to "de un año a otro"),
            "QUINCENAL" to ("periodos" to "de un periodo a otro"), // Uno que esta versión no conoce.
        )
        for ((tipo, palabras) in esperados) {
            val (varios, deUnoAOtro) = palabras
            assertEquals(
                listOf(
                    "Se calculó con 6 $varios de ventas",
                    "Con más $varios, será más firme.",
                    "Cambian mucho $deUnoAOtro. Úsala con cuidado.",
                ),
                textos(tipo),
            )
        }
    }
}
