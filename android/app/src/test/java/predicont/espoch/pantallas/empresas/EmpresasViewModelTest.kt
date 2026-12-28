package predicont.espoch.pantallas.empresas

import java.io.IOException
import kotlinx.coroutines.CompletableDeferred
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test
import predicont.espoch.R
import predicont.espoch.datos.EmpresaRepositorio
import predicont.espoch.datos.EstadoSesion
import predicont.espoch.datos.SesionRepositorio
import predicont.espoch.datos.local.AlmacenEnMemoria
import predicont.espoch.datos.remoto.ApiDePrueba
import predicont.espoch.datos.remoto.Consultas
import predicont.espoch.datos.remoto.Empresa
import predicont.espoch.datos.remoto.Tokens
import predicont.espoch.pantallas.ReglaPantallas
import predicont.espoch.pantallas.comun.Texto

class EmpresasViewModelTest {

    @get:Rule
    val regla = ReglaPantallas()

    private val panaderia = Empresa(3, "Panadería", "panes", "USD", "MENSUAL", tieneProyeccion = true)
    private val api = ApiDePrueba()
    private val consultas = Consultas { true }
    private val almacen = AlmacenEnMemoria(Tokens("acceso", "renovacion"))
    private val sesion = SesionRepositorio(api, consultas, almacen)
    private val viewModel by lazy { EmpresasViewModel(EmpresaRepositorio(api, consultas), sesion) }

    private val estado get() = viewModel.estado.value

    @Test
    fun `muestra las empresas que entrega la API`() {
        api.alPedirEmpresas = { listOf(panaderia) }

        viewModel.cargar()

        assertEquals(EstadoEmpresas(empresas = listOf(panaderia)), estado)
    }

    @Test
    fun `sin empresas asignadas lo dice`() {
        viewModel.cargar()

        assertEquals(EstadoEmpresas(sinEmpresas = true), estado)
    }

    @Test
    fun `si falla muestra el mensaje y conserva las empresas`() {
        api.alPedirEmpresas = { listOf(panaderia) }
        viewModel.cargar()
        api.alPedirEmpresas = { throw IOException("Sin respuesta") }

        viewModel.cargar()

        val mensaje = Texto.Propio(R.string.error_sin_respuesta)
        assertEquals(EstadoEmpresas(empresas = listOf(panaderia), mensaje = mensaje), estado)
    }

    @Test
    fun `mientras consulta no vuelve a pedir`() {
        var pedidos = 0
        val respuesta = CompletableDeferred<List<Empresa>>()
        api.alPedirEmpresas = {
            pedidos++
            respuesta.await()
        }

        viewModel.cargar()
        viewModel.cargar()

        assertEquals(EstadoEmpresas(cargando = true), estado)
        assertEquals(1, pedidos)
        respuesta.complete(listOf(panaderia))
        assertEquals(EstadoEmpresas(empresas = listOf(panaderia)), estado)
    }

    @Test
    fun `Salir cierra la sesion`() {
        viewModel.salir()

        assertEquals(EstadoSesion.Cerrada(porLaApi = false), sesion.estado.value)
    }
}
