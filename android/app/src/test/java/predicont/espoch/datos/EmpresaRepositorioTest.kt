package predicont.espoch.datos

import java.time.Duration
import kotlinx.coroutines.test.runTest
import okhttp3.OkHttpClient
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import okhttp3.mockwebserver.SocketPolicy
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Before
import org.junit.Test
import predicont.espoch.datos.local.AlmacenDatosEnMemoria
import predicont.espoch.datos.remoto.Consultas
import predicont.espoch.datos.remoto.Empresa
import predicont.espoch.datos.remoto.crearApi
import predicont.espoch.datos.remoto.crearClienteHttp

/** El camino completo de una consulta, contra un servidor simulado que contesta como la API. */
class EmpresaRepositorioTest {

    private val servidor = MockWebServer()
    private var hayInternet = true
    private lateinit var repositorio: EmpresaRepositorio

    @Before
    fun preparar() {
        servidor.start()
        repositorio = crearRepositorio(crearClienteHttp())
    }

    @After
    fun apagar() = servidor.shutdown()

    private fun crearRepositorio(cliente: OkHttpClient) =
        EmpresaRepositorio(crearApi(servidor.url("/").toString(), cliente), Consultas { hayInternet }, UltimosDatos(AlmacenDatosEnMemoria()))

    private fun contesta(codigo: Int, cuerpo: String) {
        servidor.enqueue(MockResponse().setResponseCode(codigo).setBody(cuerpo))
    }

    @Test
    fun `la lista llega con todos sus datos`() = runTest {
        contesta(
            200,
            """[
                {"id": 3, "nombre": "Panadería Ñusta", "unidad_medida": "panes", "moneda": "USD",
                 "tipo_periodo": "MENSUAL", "tiene_proyeccion": true},
                {"id": 8, "nombre": "Empresa nueva", "unidad_medida": "unidades", "moneda": "USD",
                 "tipo_periodo": "TRIMESTRAL", "tiene_proyeccion": false}
            ]""",
        )

        val esperada = listOf(
            Empresa(3, "Panadería Ñusta", "panes", "USD", "MENSUAL", tieneProyeccion = true),
            Empresa(8, "Empresa nueva", "unidades", "USD", "TRIMESTRAL", tieneProyeccion = false),
        )
        assertEquals(Respuesta.Exito(esperada), repositorio.empresas())
        assertEquals("GET /api/empresas/ HTTP/1.1", servidor.takeRequest().requestLine)
    }

    @Test
    fun `sin empresas asignadas llega una lista vacia`() = runTest {
        contesta(200, "[]")

        assertEquals(Respuesta.Exito(emptyList<Empresa>()), repositorio.empresas())
    }

    @Test
    fun `un campo nuevo en la API se ignora`() = runTest {
        contesta(
            200,
            """[{"id": 3, "nombre": "Panadería", "unidad_medida": "panes", "moneda": "USD",
                 "tipo_periodo": "MENSUAL", "tiene_proyeccion": true, "campo_nuevo": 1}]""",
        )

        val esperada = listOf(Empresa(3, "Panadería", "panes", "USD", "MENSUAL", tieneProyeccion = true))
        assertEquals(Respuesta.Exito(esperada), repositorio.empresas())
    }

    @Test
    fun `si falta un campo obligatorio se rechaza sin motivo`() = runTest {
        contesta(200, """[{"id": 3, "nombre": "Panadería"}]""")

        assertEquals(Respuesta.Rechazada(200), repositorio.empresas())
    }

    @Test
    fun `una pagina web en lugar de datos se rechaza sin motivo`() = runTest {
        contesta(200, "<html><body>Inicia sesión en esta red</body></html>")

        assertEquals(Respuesta.Rechazada(200), repositorio.empresas())
    }

    @Test
    fun `un 401 llega con su motivo`() = runTest {
        contesta(401, """{"detail": "Las credenciales de autenticación no se proveyeron."}""")

        assertEquals(
            Respuesta.Rechazada(401, "Las credenciales de autenticación no se proveyeron."),
            repositorio.empresas(),
        )
    }

    @Test
    fun `los datos tecnicos de un token vencido no son motivos por campo`() = runTest {
        contesta(
            401,
            """{"detail": "El token no sirve", "code": "token_not_valid",
                "messages": [{"token_class": "AccessToken", "message": "Token is expired"}]}""",
        )

        assertEquals(Respuesta.Rechazada(401, "El token no sirve"), repositorio.empresas())
    }

    @Test
    fun `un 403 llega con su motivo`() = runTest {
        contesta(403, """{"detail": "Tu contraseña es temporal: crea la tuya para entrar."}""")

        assertEquals(
            Respuesta.Rechazada(403, "Tu contraseña es temporal: crea la tuya para entrar."),
            repositorio.empresas(),
        )
    }

    @Test
    fun `un 400 llega con los motivos de cada campo`() = runTest {
        contesta(400, """{"username": ["Este campo es requerido."], "nueva": ["Es muy corta.", "Es muy común."]}""")

        val motivos = mapOf(
            "username" to listOf("Este campo es requerido."),
            "nueva" to listOf("Es muy corta.", "Es muy común."),
        )
        assertEquals(Respuesta.Rechazada(400, motivosPorCampo = motivos), repositorio.empresas())
    }

    @Test
    fun `un error del servidor llega sin motivo`() = runTest {
        contesta(500, "<h1>Server Error (500)</h1>")
        contesta(503, """{"detail": "Texto técnico"}""")

        assertEquals(Respuesta.Rechazada(500), repositorio.empresas())
        assertEquals(Respuesta.Rechazada(503), repositorio.empresas())
    }

    @Test
    fun `con el servidor apagado no hay respuesta`() = runTest {
        servidor.shutdown()

        assertEquals(Respuesta.SinRespuesta, repositorio.empresas())
    }

    @Test
    fun `si el servidor tarda demasiado no hay respuesta`() = runTest {
        servidor.enqueue(MockResponse().setSocketPolicy(SocketPolicy.NO_RESPONSE))
        // Solo aquí se espera poco: en las demás, una PC ocupada puede tardar más en contestar.
        val cliente = crearClienteHttp().newBuilder().readTimeout(Duration.ofMillis(500)).build()

        assertEquals(Respuesta.SinRespuesta, crearRepositorio(cliente).empresas())
    }

    @Test
    fun `si el telefono no tiene red avisa que no hay internet`() = runTest {
        servidor.shutdown()
        hayInternet = false

        assertEquals(Respuesta.SinInternet, repositorio.empresas())
    }
}
