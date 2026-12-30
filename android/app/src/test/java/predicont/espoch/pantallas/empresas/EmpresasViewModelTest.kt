package predicont.espoch.pantallas.empresas

import java.io.IOException
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Rule
import org.junit.Test
import predicont.espoch.Casos
import predicont.espoch.datos.EmpresaRepositorio
import predicont.espoch.datos.EstadoSesion
import predicont.espoch.datos.SesionRepositorio
import predicont.espoch.datos.Respuesta
import predicont.espoch.datos.UltimosDatos
import predicont.espoch.datos.local.AlmacenDatosEnMemoria
import predicont.espoch.datos.local.AlmacenEnMemoria
import predicont.espoch.datos.remoto.ApiDePrueba
import predicont.espoch.datos.remoto.Consultas
import predicont.espoch.datos.remoto.Empresa
import predicont.espoch.datos.remoto.Resumen
import predicont.espoch.datos.remoto.Tokens
import predicont.espoch.datos.remoto.rechazo
import predicont.espoch.pantallas.ReglaPantallas
import predicont.espoch.pantallas.comun.Reintento
import predicont.espoch.pantallas.comun.Texto
import predicont.espoch.pantallas.comun.avisoDe
import predicont.espoch.pantallas.comun.avisoDeEspera

class EmpresasViewModelTest {

    @get:Rule
    val regla = ReglaPantallas()

    private val panaderia = Empresa(3, "Panadería", "panes", "USD", "MENSUAL", tieneProyeccion = true)
    private val api = ApiDePrueba()
    private val consultas = Consultas { true }
    private var hora = 1_000L
    private val ultimos = UltimosDatos(AlmacenDatosEnMemoria(), reloj = { hora }, hilo = Dispatchers.Unconfined)
    private val almacen = AlmacenEnMemoria(Tokens("acceso", "renovacion"))
    private val sesion = SesionRepositorio(api, consultas, almacen, alCerrar = ultimos::borrarTodo)
    private val viewModel by lazy { EmpresasViewModel(EmpresaRepositorio(api, consultas, ultimos), sesion) }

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
    fun `si falla muestra el aviso y conserva las empresas`() {
        api.alPedirEmpresas = { listOf(panaderia) }
        viewModel.cargar()
        api.alPedirEmpresas = { throw IOException("Sin respuesta") }

        viewModel.cargar()

        val aviso = avisoDe(Respuesta.SinRespuesta, 1_000)
        assertEquals(EstadoEmpresas(empresas = listOf(panaderia), aviso = aviso), estado)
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
    fun `si falla un resumen esa empresa conserva el ultimo con su fecha`() {
        val (primera, segunda) = empresas.map { it.id }
        api.alPedirEmpresas = { empresas }
        api.alPedirResumen = resumenes::getValue
        viewModel.cargar()
        api.alPedirResumen = { id -> if (id == primera) throw rechazo(500) else Casos.caso1SinPrecio.resumen }
        hora = 2_000

        viewModel.cargar()

        // Las demás se ven con lo nuevo. La fecha es la de lo que no se pudo actualizar.
        val esperados = mapOf(primera to Casos.caso1.resumen, segunda to Casos.caso1SinPrecio.resumen)
        val aviso = avisoDe(Respuesta.Rechazada(500), 1_000)
        assertEquals(EstadoEmpresas(empresas = empresas, resumenes = esperados, aviso = aviso), estado)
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

    /** Otro ViewModel con los mismos datos guardados, como al volver a abrir la app. */
    private fun abrirDeNuevo() = EmpresasViewModel(EmpresaRepositorio(api, consultas, ultimos), sesion)

    private fun contestarTodo() {
        api.alPedirEmpresas = { empresas }
        api.alPedirResumen = resumenes::getValue
    }

    @Test
    fun `si falla un resumen que nunca llego queda solo el nombre, sin aviso`() {
        val (primera, segunda) = empresas.map { it.id }
        api.alPedirEmpresas = { empresas }
        api.alPedirResumen = { id -> if (id == primera) throw rechazo(500) else resumenes.getValue(id) }

        viewModel.cargar()

        assertEquals(EstadoEmpresas(empresas = empresas, resumenes = resumenes - primera), estado)
        assertEquals(setOf(segunda), estado?.resumenes?.keys)
    }

    /** CP-28 */
    @Test
    fun `sin conexion se ven las tarjetas guardadas con la fecha mas antigua`() {
        contestarTodo()
        viewModel.cargar()
        // Después se abrió una empresa: su resumen es más nuevo que lo demás.
        hora = 2_000
        runBlocking { ultimos.guardarResumen(empresas[0].id, Casos.caso1SinPrecio.resumen, ultimos.turno) }
        api.alPedirEmpresas = { throw IOException("Sin respuesta") }

        val otro = abrirDeNuevo()
        otro.cargar()

        val vistos = resumenes + (empresas[0].id to Casos.caso1SinPrecio.resumen)
        val aviso = avisoDe(Respuesta.SinRespuesta, 1_000)
        assertEquals(EstadoEmpresas(empresas = empresas, resumenes = vistos, aviso = aviso), otro.estado.value)
    }

    @Test
    fun `sin conexion y sin nada guardado sale solo el aviso`() {
        api.alPedirEmpresas = { throw IOException("Sin respuesta") }

        viewModel.cargar()

        assertEquals(EstadoEmpresas(aviso = avisoDe(Respuesta.SinRespuesta, null)), estado)
    }

    @Test
    fun `al reintentar el aviso sigue hasta que contesta`() {
        contestarTodo()
        viewModel.cargar()
        api.alPedirEmpresas = { throw IOException("Sin respuesta") }
        viewModel.cargar()
        val aviso = checkNotNull(avisoDe(Respuesta.SinRespuesta, 1_000))
        val completo = EstadoEmpresas(empresas = empresas, resumenes = resumenes)
        val respuesta = CompletableDeferred<List<Empresa>>()
        api.alPedirEmpresas = { respuesta.await() }

        viewModel.cargar()

        assertEquals(completo.copy(cargando = true, aviso = aviso.copy(reintento = Reintento.ESPERANDO)), estado)
        respuesta.complete(empresas)
        assertEquals(completo, estado)
    }

    @Test
    fun `si tarda mas de 5 segundos dice de cuando es lo que se ve`() {
        contestarTodo()
        viewModel.cargar()
        val respuesta = CompletableDeferred<List<Empresa>>()
        api.alPedirEmpresas = { respuesta.await() }
        val otro = abrirDeNuevo()
        val completo = EstadoEmpresas(empresas = empresas, resumenes = resumenes)

        otro.cargar()
        regla.avanzar(4_900)
        assertEquals(completo.copy(cargando = true), otro.estado.value)
        regla.avanzar(200)
        assertEquals(completo.copy(cargando = true, aviso = avisoDeEspera(1_000)), otro.estado.value)

        respuesta.complete(empresas)
        assertEquals(completo, otro.estado.value)
    }

    @Test
    fun `una empresa a la que se perdio el acceso queda sin su resumen`() {
        contestarTodo()
        viewModel.cargar()
        val (primera, segunda) = empresas.map { it.id }
        api.alPedirResumen = { id -> if (id == primera) throw rechazo(403) else resumenes.getValue(id) }

        viewModel.cargar()

        assertEquals(EstadoEmpresas(empresas = empresas, resumenes = resumenes - primera), estado)
        assertEquals(setOf(segunda), estado?.resumenes?.keys)
        assertNull(runBlocking { ultimos.resumen(primera) })
    }

    @Test
    fun `si la API no deja ver las empresas dice por que, sin reintentar`() {
        api.alPedirEmpresas = { throw rechazo(403, """{"detail": "Motivo de la API"}""") }

        viewModel.cargar()

        assertEquals(EstadoEmpresas(mensaje = Texto.DeLaApi("Motivo de la API")), estado)
    }

    @Test
    fun `al salir no queda nada guardado`() {
        contestarTodo()
        viewModel.cargar()

        viewModel.salir()

        assertNull(runBlocking { ultimos.empresas() })
        for (id in resumenes.keys) assertNull(runBlocking { ultimos.resumen(id) })
    }
}
