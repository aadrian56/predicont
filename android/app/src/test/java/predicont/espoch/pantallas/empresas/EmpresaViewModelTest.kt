package predicont.espoch.pantallas.empresas

import java.io.IOException
import kotlinx.coroutines.CompletableDeferred
import org.junit.Assert.assertEquals
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import predicont.espoch.Casos
import predicont.espoch.R
import predicont.espoch.datos.EmpresaRepositorio
import predicont.espoch.datos.remoto.ApiDePrueba
import predicont.espoch.datos.remoto.Consultas
import predicont.espoch.datos.remoto.DatosEmpresa
import predicont.espoch.datos.remoto.Presupuesto
import predicont.espoch.datos.remoto.Proyeccion
import predicont.espoch.datos.remoto.Resumen
import predicont.espoch.datos.remoto.rechazo
import predicont.espoch.pantallas.ReglaPantallas
import predicont.espoch.pantallas.comun.Texto

class EmpresaViewModelTest {

    @get:Rule
    val regla = ReglaPantallas()

    private val empresa = Casos.empresas.first()
    private val api = ApiDePrueba()
    private var hayInternet = true
    private val pedidos = mutableListOf<String>()
    private val viewModel by lazy { EmpresaViewModel(empresa, EmpresaRepositorio(api, Consultas { hayInternet })) }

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
    fun `si una falla se ve lo demas con el mensaje`() {
        api.alPedirPresupuesto = { throw IOException("Sin respuesta") }

        viewModel.cargar()

        val mensaje = Texto.Propio(R.string.error_sin_respuesta)
        assertEquals(completo.copy(presupuesto = null, mensaje = mensaje), estado)
    }

    @Test
    fun `al volver sin conexion quedan los datos anteriores`() {
        viewModel.cargar()
        hayInternet = false
        fallarTodo { IOException("Sin red") }

        viewModel.cargar()

        assertEquals(completo.copy(mensaje = Texto.Propio(R.string.error_sin_internet)), estado)
    }

    @Test
    fun `mientras vuelve a consultar se ve lo anterior y se quita el mensaje`() {
        api.alPedirPresupuesto = { throw rechazo(500) }
        viewModel.cargar()
        val anterior = completo.copy(presupuesto = null)
        assertEquals(anterior.copy(mensaje = Texto.Propio(R.string.error_servidor)), estado)
        val resumen = CompletableDeferred<Resumen>()
        api.alPedirResumen = { resumen.await() }

        viewModel.cargar()

        assertEquals(anterior.copy(cargando = true), estado)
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
}
