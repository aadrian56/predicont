package predicont.espoch.pantallas.empresas

import java.io.IOException
import kotlinx.coroutines.CompletableDeferred
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test
import predicont.espoch.Casos
import predicont.espoch.R
import predicont.espoch.datos.EmpresaRepositorio
import predicont.espoch.datos.EstadoSesion
import predicont.espoch.datos.SesionRepositorio
import predicont.espoch.datos.local.AlmacenEnMemoria
import predicont.espoch.datos.remoto.ApiDePrueba
import predicont.espoch.datos.remoto.Consultas
import predicont.espoch.datos.remoto.Empresa
import predicont.espoch.datos.remoto.Resumen
import predicont.espoch.datos.remoto.Tokens
import predicont.espoch.datos.remoto.rechazo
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

    /** Los Casos 1 y 2, que tienen proyección, y una tercera empresa que no. */
    private val empresas = Casos.empresas
    private val resumenes = mapOf(empresas[0].id to Casos.caso1.resumen, empresas[1].id to Casos.caso2.resumen)

    @Test
    fun `pide el resumen solo de las empresas con proyeccion`() {
        val pedidos = mutableListOf<Long>()
        api.alPedirEmpresas = { empresas }
        api.alPedirResumen = { id -> pedidos += id; resumenes.getValue(id) }

        viewModel.cargar()

        assertEquals(listOf(empresas[0].id, empresas[1].id), pedidos)
        assertEquals(EstadoEmpresas(empresas = empresas, resumenes = resumenes), estado)
    }

    @Test
    fun `las empresas se ven sin esperar los resumenes y cada uno llega por su cuenta`() {
        val respuestas = resumenes.mapValues { CompletableDeferred<Resumen>() }
        api.alPedirEmpresas = { empresas }
        api.alPedirResumen = { id -> respuestas.getValue(id).await() }
        val (primera, segunda) = empresas.map { it.id }

        viewModel.cargar()
        val soloNombres = EstadoEmpresas(cargando = true, empresas = empresas)
        assertEquals(soloNombres, estado)

        // El segundo llega antes que el primero.
        respuestas.getValue(segunda).complete(Casos.caso2.resumen)
        assertEquals(soloNombres.copy(resumenes = mapOf(segunda to Casos.caso2.resumen)), estado)
        respuestas.getValue(primera).complete(Casos.caso1.resumen)
        assertEquals(EstadoEmpresas(empresas = empresas, resumenes = resumenes), estado)
    }

    @Test
    fun `si falla un resumen esa empresa queda solo con su nombre`() {
        val (primera, segunda) = empresas.map { it.id }
        api.alPedirEmpresas = { empresas }
        api.alPedirResumen = resumenes::getValue
        viewModel.cargar()
        api.alPedirResumen = { id -> if (id == primera) throw rechazo(500) else resumenes.getValue(id) }

        viewModel.cargar()

        // Aunque antes tuviera datos, y sin un mensaje: las demás sí se ven.
        assertEquals(EstadoEmpresas(empresas = empresas, resumenes = resumenes - primera), estado)
        assertEquals(setOf(segunda), estado?.resumenes?.keys)
    }

    @Test
    fun `mientras vuelve a consultar se ven los resumenes anteriores`() {
        api.alPedirEmpresas = { empresas }
        api.alPedirResumen = resumenes::getValue
        viewModel.cargar()
        val respuesta = CompletableDeferred<Resumen>()
        api.alPedirResumen = { respuesta.await() }

        viewModel.cargar()

        assertEquals(EstadoEmpresas(cargando = true, empresas = empresas, resumenes = resumenes), estado)
    }

    @Test
    fun `una empresa que ya no tiene proyeccion o que ya no esta pierde su resumen`() {
        api.alPedirEmpresas = { empresas }
        api.alPedirResumen = resumenes::getValue
        viewModel.cargar()
        val quedan = listOf(empresas[0].copy(tieneProyeccion = false))
        api.alPedirEmpresas = { quedan }

        viewModel.cargar()

        assertEquals(EstadoEmpresas(empresas = quedan), estado)
    }

    @Test
    fun `Salir cierra la sesion`() {
        viewModel.salir()

        assertEquals(EstadoSesion.Cerrada(porLaApi = false), sesion.estado.value)
    }
}
