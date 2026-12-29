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
}
