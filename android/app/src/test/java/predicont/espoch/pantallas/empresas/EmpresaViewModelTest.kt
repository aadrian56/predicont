package predicont.espoch.pantallas.empresas

import java.io.IOException
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.Dispatchers
import org.junit.Assert.assertEquals
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import predicont.espoch.Casos
import predicont.espoch.datos.EmpresaRepositorio
import predicont.espoch.datos.Respuesta
import predicont.espoch.datos.UltimosDatos
import predicont.espoch.datos.local.AlmacenDatosEnMemoria
import predicont.espoch.datos.remoto.ApiDePrueba
import predicont.espoch.datos.remoto.Consultas
import predicont.espoch.datos.remoto.DatosEmpresa
import predicont.espoch.datos.remoto.Presupuesto
import predicont.espoch.datos.remoto.Proyeccion
import predicont.espoch.datos.remoto.Resumen
import predicont.espoch.datos.remoto.rechazo
import predicont.espoch.pantallas.ReglaPantallas
import predicont.espoch.pantallas.comun.Reintento
import predicont.espoch.pantallas.comun.Texto
import predicont.espoch.pantallas.comun.avisoDe
import predicont.espoch.pantallas.comun.avisoDeEspera

class EmpresaViewModelTest {

    @get:Rule
    val regla = ReglaPantallas()

    private val empresa = Casos.empresas.first()
    private val api = ApiDePrueba()
    private var hayInternet = true
    private val pedidos = mutableListOf<String>()
    private val ultimos = UltimosDatos(AlmacenDatosEnMemoria(), reloj = { hora }, hilo = Dispatchers.Unconfined)
    private var hora = 1_000L
    private val viewModel by lazy { EmpresaViewModel(empresa, EmpresaRepositorio(api, Consultas { hayInternet }, ultimos)) }

    private val estado get() = viewModel.estado.value

    private val completo = EstadoEmpresa(
        resumen = Casos.caso1.resumen,
        presupuesto = Casos.caso1.presupuesto,
        datos = Casos.caso1.datos,
        proyeccion = Casos.caso1.proyeccion,
    )

    /** La API contesta todo. Cada prueba cambia después lo que necesita. */
    @Before
    fun contestarTodo() {
        api.alPedirResumen = { pedidos += "resumen $it"; Casos.caso1.resumen }
        api.alPedirPresupuesto = { pedidos += "presupuesto $it"; Casos.caso1.presupuesto }
        api.alPedirDatos = { pedidos += "datos $it"; Casos.caso1.datos }
        api.alPedirProyeccion = { pedidos += "proyeccion $it"; Casos.caso1.proyeccion }
    }

    private fun fallarTodo(error: () -> Exception) {
        api.alPedirResumen = { throw error() }
        api.alPedirPresupuesto = { throw error() }
        api.alPedirDatos = { throw error() }
        api.alPedirProyeccion = { throw error() }
    }

    @Test
    fun `antes de consultar no hay datos`() {
        assertEquals(EstadoEmpresa(), estado)
        assertEquals(emptyList<String>(), pedidos)
    }

    @Test
    fun `pide las cuatro consultas de la empresa abierta`() {
        viewModel.cargar()

        val id = empresa.id
        assertEquals(setOf("resumen $id", "presupuesto $id", "datos $id", "proyeccion $id"), pedidos.toSet())
        assertEquals(4, pedidos.size)
        assertEquals(completo, estado)
    }

    @Test
    fun `las cuatro salen a la vez y cada dato se ve apenas llega`() {
        val resumen = CompletableDeferred<Resumen>()
        val presupuesto = CompletableDeferred<Presupuesto>()
        val datos = CompletableDeferred<DatosEmpresa>()
        val proyeccion = CompletableDeferred<Proyeccion>()
        api.alPedirResumen = { resumen.await() }
        api.alPedirPresupuesto = { presupuesto.await() }
        api.alPedirDatos = { datos.await() }
        api.alPedirProyeccion = { proyeccion.await() }

        viewModel.cargar()
        assertEquals(EstadoEmpresa(cargando = true), estado)

        // Llegan al revés de como se piden: ninguna espera a las otras.
        proyeccion.complete(Casos.caso1.proyeccion)
        assertEquals(EstadoEmpresa(cargando = true, proyeccion = Casos.caso1.proyeccion), estado)
        datos.complete(Casos.caso1.datos)
        presupuesto.complete(Casos.caso1.presupuesto)
        assertEquals(completo.copy(cargando = true, resumen = null), estado)
        resumen.complete(Casos.caso1.resumen)
        assertEquals(completo, estado)
    }

    @Test
    fun `mientras consulta no vuelve a pedir`() {
        val resumen = CompletableDeferred<Resumen>()
        api.alPedirResumen = { pedidos += "resumen"; resumen.await() }

        viewModel.cargar()
        viewModel.cargar()

        assertEquals(4, pedidos.size)
        resumen.complete(Casos.caso1.resumen)
        viewModel.cargar()
        assertEquals(8, pedidos.size)
    }

    @Test
    fun `si una falla y no hay nada guardado se ve lo demas con el aviso`() {
        api.alPedirPresupuesto = { throw IOException("Sin respuesta") }

        viewModel.cargar()

        val aviso = avisoDe(Respuesta.SinRespuesta, fecha = null, llegoUnaParte = true)
        assertEquals(completo.copy(presupuesto = null, aviso = aviso), estado)
    }

    @Test
    fun `al volver sin conexion quedan los datos anteriores`() {
        viewModel.cargar()
        hayInternet = false
        fallarTodo { IOException("Sin red") }

        viewModel.cargar()

        assertEquals(completo.copy(aviso = avisoDe(Respuesta.SinInternet, 1_000)), estado)
    }

    @Test
    fun `mientras vuelve a consultar se ven lo anterior y el aviso`() {
        api.alPedirPresupuesto = { throw rechazo(500) }
        viewModel.cargar()
        val anterior = completo.copy(presupuesto = null)
        val aviso = checkNotNull(avisoDe(Respuesta.Rechazada(500), fecha = null, llegoUnaParte = true))
        assertEquals(anterior.copy(aviso = aviso), estado)
        val resumen = CompletableDeferred<Resumen>()
        api.alPedirResumen = { resumen.await() }

        viewModel.cargar()

        assertEquals(anterior.copy(cargando = true, aviso = aviso.copy(reintento = Reintento.ESPERANDO)), estado)
    }

    @Test
    fun `sin acceso o sin proyeccion se borra lo que se veia y se dice por que`() {
        val motivos = mapOf(
            403 to "No tienes acceso a esta empresa.",
            404 to "Esta empresa todavía no tiene una proyección.",
        )
        for ((codigo, motivo) in motivos) {
            contestarTodo()
            viewModel.cargar()
            assertEquals(completo, estado)
            // Basta con que lo diga una, aunque otra falle por otra causa.
            api.alPedirResumen = { throw IOException("Sin respuesta") }
            api.alPedirProyeccion = { throw rechazo(codigo, """{"detail": "$motivo"}""") }

            viewModel.cargar()

            assertEquals(EstadoEmpresa(mensaje = Texto.DeLaApi(motivo)), estado)
        }
    }

    /** Otro ViewModel con los mismos datos guardados, como al volver a abrir la empresa. */
    private fun abrirDeNuevo() = EmpresaViewModel(empresa, EmpresaRepositorio(api, Consultas { hayInternet }, ultimos))

    /** CP-28 */
    @Test
    fun `sin conexion se ve lo ultimo consultado con su fecha`() {
        viewModel.cargar()
        hora = 9_000_000
        hayInternet = false
        fallarTodo { IOException("Sin red") }

        val otro = abrirDeNuevo()
        otro.cargar()

        assertEquals(completo.copy(aviso = avisoDe(Respuesta.SinInternet, 1_000)), otro.estado.value)
        assertEquals("150016.20", otro.estado.value?.resumen?.totales?.ventasNetas?.toPlainString())
    }

    @Test
    fun `sin conexion y sin nada guardado sale solo el aviso`() {
        hayInternet = false
        fallarTodo { IOException("Sin red") }

        viewModel.cargar()

        assertEquals(EstadoEmpresa(aviso = avisoDe(Respuesta.SinInternet, null)), estado)
    }

    @Test
    fun `lo guardado se ve enseguida y lo nuevo llega junto`() {
        viewModel.cargar()
        val nuevo = Casos.caso1SinPrecio
        val proyeccion = CompletableDeferred<Proyeccion>()
        api.alPedirResumen = { nuevo.resumen }
        api.alPedirPresupuesto = { nuevo.presupuesto }
        api.alPedirDatos = { nuevo.datos }
        api.alPedirProyeccion = { proyeccion.await() }

        val otro = abrirDeNuevo()
        otro.cargar()

        assertEquals(completo.copy(cargando = true), otro.estado.value)
        proyeccion.complete(nuevo.proyeccion)
        assertEquals(
            EstadoEmpresa(false, nuevo.resumen, nuevo.presupuesto, nuevo.datos, nuevo.proyeccion),
            otro.estado.value,
        )
    }

    @Test
    fun `si tarda mas de 5 segundos dice de cuando es lo que se ve`() {
        viewModel.cargar()
        val resumen = CompletableDeferred<Resumen>()
        api.alPedirResumen = { resumen.await() }
        val otro = abrirDeNuevo()

        otro.cargar()
        regla.avanzar(4_900)
        assertEquals(completo.copy(cargando = true), otro.estado.value)
        regla.avanzar(200)
        assertEquals(completo.copy(cargando = true, aviso = avisoDeEspera(1_000)), otro.estado.value)

        resumen.complete(Casos.caso1.resumen)
        assertEquals(completo, otro.estado.value)
        regla.avanzar(10_000)
        assertEquals(completo, otro.estado.value)
    }

    @Test
    fun `si falla una se ven los cuatro guardados sin mezclar`() {
        viewModel.cargar()
        api.alPedirResumen = { Casos.caso2.resumen }
        api.alPedirPresupuesto = { throw rechazo(500) }

        viewModel.cargar()

        assertEquals(completo.copy(aviso = avisoDe(Respuesta.Rechazada(500), 1_000)), estado)
    }

    @Test
    fun `sin nada guardado no se mezcla lo que llego en dos intentos`() {
        api.alPedirPresupuesto = { throw IOException("Sin respuesta") }
        viewModel.cargar()
        contestarTodo()
        api.alPedirDatos = { throw IOException("Sin respuesta") }

        viewModel.cargar()

        val aviso = avisoDe(Respuesta.SinRespuesta, fecha = null, llegoUnaParte = true)
        assertEquals(completo.copy(datos = null, aviso = aviso), estado)
    }

    @Test
    fun `al reintentar con conexion el aviso desaparece y se ven los datos nuevos`() {
        viewModel.cargar()
        fallarTodo { IOException("Sin respuesta") }
        viewModel.cargar()
        contestarTodo()
        api.alPedirResumen = { Casos.caso1SinPrecio.resumen }
        hora = 5_000

        viewModel.cargar()

        assertEquals(completo.copy(resumen = Casos.caso1SinPrecio.resumen), estado)
        fallarTodo { IOException("Sin respuesta") }
        viewModel.cargar()
        assertEquals(avisoDe(Respuesta.SinRespuesta, 5_000), estado?.aviso)
    }

    @Test
    fun `sin acceso tampoco queda guardado`() {
        viewModel.cargar()
        api.alPedirDatos = { throw rechazo(403, """{"detail": "No tienes acceso a esta empresa."}""") }
        viewModel.cargar()
        hayInternet = false
        fallarTodo { IOException("Sin red") }

        val otro = abrirDeNuevo()
        otro.cargar()

        assertEquals(EstadoEmpresa(aviso = avisoDe(Respuesta.SinInternet, null)), otro.estado.value)
    }
}
