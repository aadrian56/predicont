package predicont.espoch.datos

import kotlinx.coroutines.test.runTest
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Before
import org.junit.Test
import predicont.espoch.datos.local.AlmacenEnMemoria
import predicont.espoch.datos.remoto.ClaveNueva
import predicont.espoch.datos.remoto.Consultas
import predicont.espoch.datos.remoto.Credenciales
import predicont.espoch.datos.remoto.Tokens
import predicont.espoch.datos.remoto.crearApi
import predicont.espoch.datos.remoto.crearClienteHttp

/** Abrir y cerrar la sesión, contra un servidor simulado que contesta como la API. */
class SesionRepositorioTest {

    private val servidor = MockWebServer()
    private val almacen = AlmacenEnMemoria()
    private val tokens = Tokens("acceso-1", "renovacion-1")

    /** Cuántas veces se pidió borrar los datos guardados, y qué tokens quedaban entonces. */
    private var borrados = 0
    private var tokensAlBorrar: Tokens? = null

    @Before
    fun encender() = servidor.start()

    @After
    fun apagar() = servidor.shutdown()

    private fun crearSesion() = SesionRepositorio(
        crearApi(servidor.url("/").toString(), crearClienteHttp()),
        Consultas { true },
        almacen,
        alCerrar = {
            borrados++
            tokensAlBorrar = almacen.guardado
        },
    )

    private fun contesta(codigo: Int, cuerpo: String) {
        servidor.enqueue(MockResponse().setResponseCode(codigo).setBody(cuerpo))
    }

    private fun entregaTokens() = contesta(200, """{"refresh": "renovacion-1", "access": "acceso-1"}""")

    private fun comprobarCerrada(sesion: SesionRepositorio) {
        assertEquals(EstadoSesion.Cerrada(porLaApi = false), sesion.estado.value)
        assertNull(sesion.tokens)
        assertNull(almacen.guardado)
    }

    @Test
    fun `al entrar envia lo escrito sin cambios y guarda los dos tokens`() = runTest {
        entregaTokens()
        val sesion = crearSesion()

        assertEquals(Respuesta.Exito(tokens), sesion.iniciar("ana", " Clave con espacios "))

        assertEquals(EstadoSesion.Abierta(tokens), sesion.estado.value)
        assertEquals(tokens, almacen.guardado)
        val pedido = servidor.takeRequest()
        assertEquals("POST /api/sesion/ HTTP/1.1", pedido.requestLine)
        assertEquals("""{"username":"ana","password":" Clave con espacios "}""", pedido.body.readUtf8())
        assertNull(pedido.getHeader("Authorization"))
    }

    @Test
    fun `si la API no deja entrar no se guarda nada`() = runTest {
        val sesion = crearSesion()

        for (codigo in listOf(400, 401, 403, 429, 500)) {
            contesta(codigo, """{"detail": "Motivo"}""")

            assertEquals(codigo, (sesion.iniciar("ana", "clave") as Respuesta.Rechazada).codigo)
            comprobarCerrada(sesion)
        }
    }

    @Test
    fun `sin respuesta del servidor no se guarda nada`() = runTest {
        val sesion = crearSesion()
        servidor.shutdown()

        assertEquals(Respuesta.SinRespuesta, sesion.iniciar("ana", "clave"))
        comprobarCerrada(sesion)
    }

    /** CP-26: con la temporal no hay tokens; con la nueva entra, y la temporal ya no sirve. */
    @Test
    fun `con la contrasena temporal no entra y con la nueva si`() = runTest {
        val sesion = crearSesion()
        val motivo = "Tu contraseña es temporal: crea la tuya para entrar."
        contesta(403, """{"detail": "$motivo"}""")
        assertEquals(Respuesta.Rechazada(403, motivo), sesion.iniciar("ana", "temporal"))
        comprobarCerrada(sesion)

        entregaTokens()
        assertEquals(Respuesta.Exito(tokens), sesion.iniciar("ana", "nueva"))
        assertEquals(EstadoSesion.Abierta(tokens), sesion.estado.value)

        sesion.cerrar()
        contesta(401, """{"detail": "No active account found with the given credentials"}""")
        assertEquals(401, (sesion.iniciar("ana", "temporal") as Respuesta.Rechazada).codigo)
        comprobarCerrada(sesion)
    }

    /** CP-26 completo: el 403, la contraseña nueva que abre la sesión y la temporal que ya no sirve. */
    @Test
    fun `al crear la contrasena entra directo y la temporal ya no sirve`() = runTest {
        val sesion = crearSesion()
        contesta(403, """{"detail": "Tu contraseña es temporal: crea la tuya para entrar."}""")
        assertEquals(403, (sesion.iniciar("ana", "temporal") as Respuesta.Rechazada).codigo)
        comprobarCerrada(sesion)

        entregaTokens()
        assertEquals(Respuesta.Exito(tokens), sesion.crearClave("ana", "temporal", "nueva-larga"))
        assertEquals(EstadoSesion.Abierta(tokens), sesion.estado.value)
        assertEquals(tokens, almacen.guardado)

        sesion.cerrar()
        contesta(401, """{"detail": "No active account found with the given credentials"}""")
        assertEquals(401, (sesion.iniciar("ana", "temporal") as Respuesta.Rechazada).codigo)
        comprobarCerrada(sesion)
    }

    @Test
    fun `al crear la contrasena envia lo escrito sin cambios y sin token`() = runTest {
        entregaTokens()

        val respuesta = crearSesion().crearClave("ana", " temporal ", " nueva con espacios ")

        assertEquals(Respuesta.Exito(tokens), respuesta)
        val pedido = servidor.takeRequest()
        assertEquals("POST /api/sesion/clave/ HTTP/1.1", pedido.requestLine)
        assertEquals(
            """{"username":"ana","password":" temporal ","nueva":" nueva con espacios "}""",
            pedido.body.readUtf8(),
        )
        assertNull(pedido.getHeader("Authorization"))
    }

    @Test
    fun `si la API no cambia la contrasena no se guarda nada`() = runTest {
        val sesion = crearSesion()

        for (codigo in listOf(400, 401, 403, 429, 500)) {
            contesta(codigo, """{"detail": "Motivo"}""")

            assertEquals(codigo, (sesion.crearClave("ana", "temporal", "nueva") as Respuesta.Rechazada).codigo)
            comprobarCerrada(sesion)
        }
    }

    @Test
    fun `si no llega la respuesta al crear la contrasena no se guarda nada`() = runTest {
        val sesion = crearSesion()
        servidor.shutdown()

        assertEquals(Respuesta.SinRespuesta, sesion.crearClave("ana", "temporal", "nueva"))
        comprobarCerrada(sesion)
    }

    @Test
    fun `con una sesion guardada la app empieza con la sesion abierta`() {
        almacen.guardado = tokens

        val sesion = crearSesion()

        assertEquals(EstadoSesion.Abierta(tokens), sesion.estado.value)
        assertEquals(tokens, sesion.tokens)
    }

    @Test
    fun `sin una sesion guardada la app empieza cerrada`() = comprobarCerrada(crearSesion())

    @Test
    fun `al salir se borran los tokens`() {
        almacen.guardado = tokens
        val sesion = crearSesion()

        sesion.cerrar()

        comprobarCerrada(sesion)
    }

    @Test
    fun `al salir se borran los datos antes de volver al inicio`() {
        almacen.guardado = tokens
        lateinit var sesion: SesionRepositorio
        var estadoAlBorrar: EstadoSesion? = null
        val api = crearApi(servidor.url("/").toString(), crearClienteHttp())
        sesion = SesionRepositorio(api, Consultas { true }, almacen, alCerrar = { estadoAlBorrar = sesion.estado.value })

        sesion.cerrar()

        assertEquals(EstadoSesion.Abierta(tokens), estadoAlBorrar)
        assertEquals(EstadoSesion.Cerrada(porLaApi = false), sesion.estado.value)
    }

    @Test
    fun `los datos se borran al salir, cuando la API cierra la sesion y al empezar sin una`() {
        crearSesion()
        assertEquals("Sin sesión al abrir la app", 1, borrados)

        almacen.guardado = tokens
        val sesion = crearSesion()
        assertEquals("Con una sesión guardada no se borra nada", 1, borrados)

        sesion.reemplazar(tokens, Tokens("acceso-2", "renovacion-2"))
        assertEquals("Al renovar tampoco", 1, borrados)

        sesion.cerrar()
        assertEquals(2, borrados)
        assertNull("Primero se borran los tokens", tokensAlBorrar)

        sesion.guardar(tokens)
        assertEquals("Al entrar tampoco", 2, borrados)
        sesion.cerrarPorLaApi(Tokens("otro", "otro"))
        assertEquals("Los tokens rechazados ya no son los de esta sesión", 2, borrados)
        sesion.cerrarPorLaApi(tokens)
        assertEquals(3, borrados)
    }

    @Test
    fun `ni los tokens ni la contrasena salen al convertirse en texto`() {
        val textos = listOf(
            tokens,
            Respuesta.Exito(tokens),
            EstadoSesion.Abierta(tokens),
            Credenciales("ana", "secreta"),
            ClaveNueva("ana", "secreta", "secreta-nueva"),
        )

        for (texto in textos.map { it.toString() }) {
            for (secreto in listOf("acceso-1", "renovacion-1", "secreta")) {
                assertFalse(texto, texto.contains(secreto))
            }
        }
    }
}
