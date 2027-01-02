package predicont.espoch.datos.remoto

import java.util.concurrent.CyclicBarrier
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicInteger
import kotlinx.coroutines.async
import kotlinx.coroutines.awaitAll
import kotlinx.coroutines.test.runTest
import okhttp3.mockwebserver.Dispatcher
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import okhttp3.mockwebserver.RecordedRequest
import okhttp3.mockwebserver.SocketPolicy
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import predicont.espoch.datos.EmpresaRepositorio
import predicont.espoch.datos.EstadoSesion
import predicont.espoch.datos.Respuesta
import predicont.espoch.datos.SesionRepositorio
import predicont.espoch.datos.UltimosDatos
import predicont.espoch.datos.local.AlmacenDatosEnMemoria
import predicont.espoch.datos.local.AlmacenEnMemoria

/** El token en las consultas, su renovación y el cierre de la sesión cuando la API la rechaza. */
class InterceptorSesionTest {

    private val servidor = MockWebServer()
    private val iniciales = Tokens("acceso-1", "renovacion-1")
    private val renovados = Tokens("acceso-2", "renovacion-2")
    private val almacen = AlmacenEnMemoria(iniciales)

    /** El único token de acceso que acepta el servidor simulado. */
    @Volatile private var aceptado = iniciales.acceso
    private var alRenovar: () -> MockResponse = { entregarRenovados(sirven = true) }
    private var alRechazar: () -> Unit = {}
    private val renovaciones = AtomicInteger()

    private var borrados = 0
    private lateinit var sesion: SesionRepositorio
    private lateinit var empresas: EmpresaRepositorio

    @Before
    fun preparar() {
        servidor.dispatcher = object : Dispatcher() {
            override fun dispatch(request: RecordedRequest) = when {
                request.path == "/api/sesion/renovar/" -> {
                    renovaciones.incrementAndGet()
                    alRenovar()
                }
                request.getHeader("Authorization") == "Bearer $aceptado" -> contesta(200, "[]")
                else -> {
                    alRechazar()
                    contesta(401, """{"detail": "El token no sirve", "code": "token_not_valid"}""")
                }
            }
        }
        servidor.start()

        val direccion = servidor.url("/").toString()
        val consultas = Consultas { true }
        val sinToken = crearClienteHttp()
        val apiSinToken = crearApi(direccion, sinToken)
        sesion = SesionRepositorio(apiSinToken, consultas, almacen, alCerrar = { borrados++ })
        val conToken = sinToken.newBuilder().addInterceptor(InterceptorSesion(sesion, apiSinToken)).build()
        empresas = EmpresaRepositorio(crearApi(direccion, conToken), consultas, UltimosDatos(AlmacenDatosEnMemoria()))
    }

    @After
    fun apagar() = servidor.shutdown()

    private fun contesta(codigo: Int, cuerpo: String) = MockResponse().setResponseCode(codigo).setBody(cuerpo)

    /** La API renueva. Si se cambió la contraseña, entrega tokens que después no acepta. */
    private fun entregarRenovados(sirven: Boolean): MockResponse {
        if (sirven) aceptado = renovados.acceso
        return contesta(200, """{"access": "${renovados.acceso}", "refresh": "${renovados.renovacion}"}""")
    }

    private fun comprobarAbiertaCon(tokens: Tokens) {
        assertEquals(EstadoSesion.Abierta(tokens), sesion.estado.value)
        assertEquals(tokens, almacen.guardado)
        assertEquals("Con la sesión abierta no se borran los datos", 0, borrados)
    }

    private fun comprobarCerrada(porLaApi: Boolean) {
        assertEquals(EstadoSesion.Cerrada(porLaApi), sesion.estado.value)
        assertNull(almacen.guardado)
        assertEquals("Al cerrarse se borran los datos", 1, borrados)
    }

    @Test
    fun `cada consulta lleva el token de acceso`() = runTest {
        assertEquals(Respuesta.Exito(emptyList<Empresa>()), empresas.empresas())

        assertEquals("Bearer acceso-1", servidor.takeRequest().getHeader("Authorization"))
        assertEquals(0, renovaciones.get())
    }

    @Test
    fun `con el token vencido renueva y repite la consulta`() = runTest {
        aceptado = "otro"

        assertEquals(Respuesta.Exito(emptyList<Empresa>()), empresas.empresas())

        comprobarAbiertaCon(renovados)
        assertEquals("GET /api/empresas/ HTTP/1.1", servidor.takeRequest().requestLine)
        val renovacion = servidor.takeRequest()
        assertEquals("POST /api/sesion/renovar/ HTTP/1.1", renovacion.requestLine)
        assertEquals("""{"refresh":"renovacion-1"}""", renovacion.body.readUtf8())
        assertNull(renovacion.getHeader("Authorization"))
        assertEquals("Bearer acceso-2", servidor.takeRequest().getHeader("Authorization"))
    }

    /** CP-24: con el usuario desactivado, la API tampoco renueva. */
    @Test
    fun `si la API no renueva porque el usuario esta desactivado cierra la sesion`() = runTest {
        aceptado = "ninguno"
        alRenovar = { contesta(401, """{"detail": "No active account found for the given token."}""") }

        assertEquals(401, (empresas.empresas() as Respuesta.Rechazada).codigo)

        comprobarCerrada(porLaApi = true)
    }

    /** CP-24: con la contraseña cambiada, la API renueva, pero el token nuevo ya no sirve. */
    @Test
    fun `si el token renovado tampoco sirve porque cambio la contrasena cierra la sesion`() = runTest {
        aceptado = "ninguno"
        alRenovar = { entregarRenovados(sirven = false) }

        assertEquals(401, (empresas.empresas() as Respuesta.Rechazada).codigo)

        comprobarCerrada(porLaApi = true)
        assertEquals(1, renovaciones.get())
    }

    @Test
    fun `cinco consultas rechazadas a la vez renuevan una sola vez`() = runTest {
        aceptado = "otro"
        // El servidor no contesta ningún 401 hasta que llegan las cinco.
        val juntas = CyclicBarrier(5)
        alRechazar = { juntas.await(30, TimeUnit.SECONDS) }

        val respuestas = List(5) { async { empresas.empresas() } }.awaitAll()

        assertEquals(List(5) { Respuesta.Exito(emptyList<Empresa>()) }, respuestas)
        assertEquals(1, renovaciones.get())
        comprobarAbiertaCon(renovados)
    }

    @Test
    fun `si al renovar no hay respuesta la sesion sigue abierta`() = runTest {
        aceptado = "otro"
        alRenovar = { MockResponse().setSocketPolicy(SocketPolicy.DISCONNECT_AFTER_REQUEST) }

        assertEquals(Respuesta.SinRespuesta, empresas.empresas())
        comprobarAbiertaCon(iniciales)
    }

    @Test
    fun `si al renovar falla el servidor la sesion sigue abierta`() = runTest {
        aceptado = "otro"
        alRenovar = { contesta(503, "<h1>Service Unavailable</h1>") }

        assertEquals(Respuesta.Rechazada(503), empresas.empresas())
        comprobarAbiertaCon(iniciales)
    }

    /** Pasa en las redes que piden registrarse. Sin cuidado, este caso cerraría la app. */
    @Test
    fun `si al renovar llega una pagina web la sesion sigue abierta`() = runTest {
        aceptado = "otro"
        alRenovar = { contesta(200, "<html><body>Regístrate en esta red</body></html>") }

        assertTrue((empresas.empresas() as Respuesta.Rechazada).codigo >= 500)
        comprobarAbiertaCon(iniciales)
    }

    @Test
    fun `si la persona sale mientras se renueva la sesion queda cerrada`() = runTest {
        aceptado = "otro"
        alRenovar = {
            sesion.cerrar()
            entregarRenovados(sirven = true)
        }

        assertEquals(401, (empresas.empresas() as Respuesta.Rechazada).codigo)
        comprobarCerrada(porLaApi = false)
    }

    @Test
    fun `sin sesion no hay token ni renovacion`() = runTest {
        sesion.cerrar()

        assertEquals(401, (empresas.empresas() as Respuesta.Rechazada).codigo)

        assertNull(servidor.takeRequest().getHeader("Authorization"))
        assertEquals(0, renovaciones.get())
        comprobarCerrada(porLaApi = false)
    }
}
