package predicont.espoch.datos

import java.io.IOException
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.UnconfinedTestDispatcher
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Before
import org.junit.Test
import predicont.espoch.Casos
import predicont.espoch.datos.local.AlmacenDatosEnMemoria
import predicont.espoch.datos.local.AlmacenEnMemoria
import predicont.espoch.datos.remoto.ApiDePrueba
import predicont.espoch.datos.remoto.Consultas
import predicont.espoch.datos.remoto.Tokens
import predicont.espoch.datos.remoto.rechazo

/** Qué queda guardado con cada consulta, con los dos repositorios unidos como en la app. */
@OptIn(ExperimentalCoroutinesApi::class)
class DatosGuardadosTest {

    private val api = ApiDePrueba()
    private val consultas = Consultas { true }
    private val almacen = AlmacenDatosEnMemoria()
    private val ultimos = UltimosDatos(almacen, reloj = { 1_000 }, hilo = Dispatchers.Unconfined)
    private val repositorio = EmpresaRepositorio(api, consultas, ultimos)
    private val sesion = SesionRepositorio(
        api,
        consultas,
        AlmacenEnMemoria(Tokens("acceso", "renovacion")),
        alCerrar = ultimos::borrarTodo,
    )
    private val caso1 = Casos.caso1.run { DatosCompletos(resumen, presupuesto, datos, proyeccion) }

    @Before
    fun contestarTodo() {
        api.alPedirEmpresas = { Casos.empresas }
        api.alPedirResumen = { Casos.caso1.resumen }
        api.alPedirPresupuesto = { Casos.caso1.presupuesto }
        api.alPedirDatos = { Casos.caso1.datos }
        api.alPedirProyeccion = { Casos.caso1.proyeccion }
    }

    @Test
    fun `cada respuesta queda guardada con su hora`() = runTest {
        repositorio.empresas()
        repositorio.resumen(1)
        val vistas = mutableListOf<Partes>()
        repositorio.completos(2) { vistas += it }

        assertEquals(Fechado(Casos.empresas, 1_000), repositorio.ultimasEmpresas())
        assertEquals(Fechado(Casos.caso1.resumen, 1_000), repositorio.ultimoResumen(1))
        assertEquals(Fechado(caso1, 1_000), repositorio.ultimosCompletos(2))
        assertEquals("Avisa cada vez que llega una", 4, vistas.size)
        assertEquals(caso1, vistas.last().completos())
    }

    @Test
    fun `si falta una de las cuatro queda lo anterior completo`() = runTest {
        repositorio.completos(1) {}
        api.alPedirResumen = { Casos.caso2.resumen }
        api.alPedirPresupuesto = { throw IOException("Sin respuesta") }

        repositorio.completos(1) {}

        assertEquals(Fechado(caso1, 1_000), repositorio.ultimosCompletos(1))
        assertEquals(Casos.caso1.resumen, repositorio.ultimoResumen(1)?.datos)
    }

    @Test
    fun `una falla no borra nada, pero perder el acceso si`() = runTest {
        for (error in listOf(IOException("Sin red"), rechazo(500), rechazo(401))) {
            repositorio.completos(1) {}
            api.alPedirResumen = { throw error }
            repositorio.completos(1) {}
            repositorio.resumen(1)
            assertEquals(caso1, repositorio.ultimosCompletos(1)?.datos)
            contestarTodo()
        }
        for (codigo in listOf(403, 404)) {
            for (id in 1L..2L) repositorio.completos(id) {}
            api.alPedirDatos = { throw rechazo(codigo) }
            repositorio.completos(1) {}
            assertNull(repositorio.ultimosCompletos(1))
            assertNull(repositorio.ultimoResumen(1))
            assertEquals(caso1, repositorio.ultimosCompletos(2)?.datos)

            contestarTodo()
            api.alPedirResumen = { throw rechazo(codigo) }
            repositorio.resumen(2)
            assertNull(repositorio.ultimosCompletos(2))
            contestarTodo()
        }
    }

    @Test
    fun `lo que llega despues de Salir no queda guardado`() = runTest(UnconfinedTestDispatcher()) {
        val puerta = CompletableDeferred<Unit>()
        api.alPedirEmpresas = { puerta.await(); Casos.empresas }
        api.alPedirResumen = { puerta.await(); Casos.caso1.resumen }
        api.alPedirPresupuesto = { puerta.await(); Casos.caso1.presupuesto }
        val pendientes = listOf(
            launch { repositorio.empresas() },
            launch { repositorio.resumen(1) },
            launch { repositorio.completos(2) {} },
        )

        sesion.cerrar()
        // Entra otra persona antes de que lleguen.
        sesion.guardar(Tokens("acceso-2", "renovacion-2"))
        puerta.complete(Unit)
        pendientes.forEach { it.join() }

        assertEquals(emptyMap<String, String>(), almacen.guardados)
        assertNull(repositorio.ultimasEmpresas())
        assertNull(repositorio.ultimoResumen(1))
        assertNull(repositorio.ultimosCompletos(2))
    }
}
