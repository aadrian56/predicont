package predicont.espoch.pantallas.comun

import java.math.BigDecimal
import org.junit.Assert.assertEquals
import org.junit.Test
import predicont.espoch.Casos

class BarrasViewTest {

    private fun alturasDe(vararg valores: String?) = alturas(valores.map { it?.let(::BigDecimal) })

    @Test
    fun `la mayor ocupa todo el alto y las demas su parte de ella`() {
        assertEquals(listOf(0.5f, 1f, 0.25f, 0f), alturasDe("100", "200", "50", "0"))
    }

    @Test
    fun `empiezan en 0 y no en la menor`() {
        // Con el Caso 1, junio se ve casi tan alto como agosto, porque vende el 90 %.
        val alturas = alturas(Casos.caso1.resumen.periodos.map { it.ventasNetas })

        assertEquals(listOf(0.9045f, 0.9414f, 1f), alturas.map { Math.round(it * 10_000) / 10_000f })
    }

    @Test
    fun `un monto que falta no tiene altura`() {
        assertEquals(listOf(1f, 0f), alturasDe("200", null))
    }

    @Test
    fun `sin montos o con todos en 0 no falla`() {
        assertEquals(listOf(0f, 0f), alturasDe(null, null))
        assertEquals(listOf(0f, 0f), alturasDe("0.00", "0"))
        assertEquals(emptyList<Float>(), alturasDe())
    }

    @Test
    fun `se usa la primera forma del texto que entra`() {
        val anchos = listOf(300, 260, 220, 180)

        assertEquals(0, elegirForma(anchos, 300))
        assertEquals(1, elegirForma(anchos, 299))
        assertEquals(2, elegirForma(anchos, 220))
        assertEquals(3, elegirForma(anchos, 180))
        // Abreviar el periodo a veces no lo hace más angosto: ahí queda la más completa de las que entran.
        assertEquals(2, elegirForma(listOf(300, 300, 200, 200), 250))
    }

    @Test
    fun `si ninguna forma entra se usa la mas angosta`() {
        assertEquals(3, elegirForma(listOf(300, 260, 220, 180), 179))
        assertEquals(1, elegirForma(listOf(300, 200, 250, 200), 100))
        assertEquals(0, elegirForma(listOf(300), 100))
    }

    @Test
    fun `sin barras no hay forma que elegir y no falla`() {
        assertEquals(0, elegirForma(emptyList(), 300))
    }
}
