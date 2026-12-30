package predicont.espoch.pantallas.detalle

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Rule
import org.junit.Test
import predicont.espoch.pantallas.ReglaPantallas

/** El periodo elegido en la pestaña del detalle. */
class DetalleViewModelTest {

    @get:Rule
    val regla = ReglaPantallas()

    private val viewModel = DetalleViewModel()

    @Test
    fun `al abrir no hay un periodo elegido`() {
        assertNull(viewModel.elegido.value)
    }

    @Test
    fun `se conserva el ultimo que se toco`() {
        viewModel.elegir(3)
        assertEquals(3, viewModel.elegido.value)

        viewModel.elegir(8)
        assertEquals(8, viewModel.elegido.value)
    }
}
