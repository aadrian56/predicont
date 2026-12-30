package predicont.espoch.pantallas.graficos

import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test
import predicont.espoch.Casos
import predicont.espoch.pantallas.ReglaPantallas

/** Lo elegido en "Gráficos": la categoría, el producto y el periodo. */
class GraficosViewModelTest {

    @get:Rule
    val regla = ReglaPantallas()

    private val viewModel = GraficosViewModel()

    private val elegido get() = viewModel.seleccion.value

    @Test
    fun `al abrir esta elegido todo`() {
        assertEquals(Seleccion(categoriaId = null, productoId = null, periodo = null), elegido)
    }

    @Test
    fun `elegir otra categoria quita el producto y deja el periodo`() {
        viewModel.elegirPeriodo(8)
        viewModel.elegirCategoria(4)
        viewModel.elegirProducto(1)
        assertEquals(Seleccion(4, 1, 8), elegido)

        viewModel.elegirCategoria(5)
        assertEquals(Seleccion(5, null, 8), elegido)
    }

    @Test
    fun `tocar la categoria de un producto elegido vuelve a la categoria completa`() {
        viewModel.elegirCategoria(4)
        viewModel.elegirProducto(1)
        viewModel.elegirCategoria(4)

        assertEquals(Seleccion(4, null, null), elegido)
    }

    @Test
    fun `Todos quita solo el producto y Todo quita los dos`() {
        viewModel.elegirPeriodo(8)
        viewModel.elegirCategoria(4)
        viewModel.elegirProducto(1)

        viewModel.elegirProducto(null)
        assertEquals(Seleccion(4, null, 8), elegido)

        viewModel.elegirCategoria(null)
        assertEquals(Seleccion(null, null, 8), elegido)
    }

    @Test
    fun `elegir un periodo no cambia la categoria ni el producto`() {
        viewModel.elegirCategoria(4)
        viewModel.elegirProducto(1)
        viewModel.elegirPeriodo(3)

        assertEquals(Seleccion(4, 1, 3), elegido)
    }

    @Test
    fun `el circulo empieza en unidades y se queda en dinero al elegir otra cosa`() {
        assertEquals(false, viewModel.enDinero.value)

        viewModel.verEnDinero(true)
        viewModel.elegirCategoria(4)
        viewModel.elegirProducto(1)
        viewModel.elegirPeriodo(8)
        viewModel.elegirCategoria(null)
        assertEquals(true, viewModel.enDinero.value)

        viewModel.verEnDinero(false)
        assertEquals(false, viewModel.enDinero.value)
        assertEquals("lo elegido no cambia", Seleccion(null, null, 8), elegido)
    }

    @Test
    fun `lo que todavia existe sigue elegido`() {
        val caso = Casos.caso2
        val (bebidas, jugo) = caso.buscar("Jugo")

        for (seleccion in listOf(Seleccion(), Seleccion(bebidas, null, 3), Seleccion(bebidas, jugo, 10))) {
            assertEquals(seleccion, seleccion.vigente(caso.datos, caso.presupuesto))
        }
    }

    @Test
    fun `lo que ya no existe deja de estar elegido`() {
        val caso = Casos.caso2
        val (bebidas, _) = caso.buscar("Bebidas")
        val otro = 99L
        fun vigente(seleccion: Seleccion) = seleccion.vigente(caso.datos, caso.presupuesto)

        assertEquals("sin la categoría", Seleccion(null, null, 3), vigente(Seleccion(otro, 1, 3)))
        assertEquals("sin el producto", Seleccion(bebidas, null, 3), vigente(Seleccion(bebidas, otro, 3)))
        assertEquals("sin el periodo", Seleccion(bebidas, null, null), vigente(Seleccion(bebidas, null, 11)))
    }

    /** Estaba elegido mayo y en la web se eliminó. */
    @Test
    fun `si se elimina el periodo elegido se vuelve al primero por vender`() {
        val caso = Casos.caso1
        val sinMayo = caso.datos.copy(historial = caso.datos.historial.dropLast(1))

        assertEquals(Seleccion(), Seleccion(periodo = 5).vigente(sinMayo, caso.presupuesto))
        assertEquals(Seleccion(periodo = 4), Seleccion(periodo = 4).vigente(sinMayo, caso.presupuesto))
    }
}
