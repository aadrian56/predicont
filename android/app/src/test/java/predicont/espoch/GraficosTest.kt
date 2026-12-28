package predicont.espoch

import com.github.mikephil.charting.data.BarEntry
import org.junit.Assert.assertEquals
import org.junit.Test

/** Los gráficos los hace HU-23. Aquí solo se comprueba que la librería está instalada. */
class GraficosTest {

    @Test
    fun `la libreria de graficos crea una barra`() {
        val barra = BarEntry(6f, 120f)

        assertEquals(6f, barra.x, 0f)
        assertEquals(120f, barra.y, 0f)
    }
}
