package predicont.espoch.pantallas.sesion

import kotlinx.coroutines.CompletableDeferred
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import predicont.espoch.R
import predicont.espoch.datos.EstadoSesion
import predicont.espoch.datos.SesionRepositorio
import predicont.espoch.datos.local.AlmacenEnMemoria
import predicont.espoch.datos.remoto.ApiDePrueba
import predicont.espoch.datos.remoto.Consultas
import predicont.espoch.datos.remoto.Credenciales
import predicont.espoch.datos.remoto.Tokens
import predicont.espoch.datos.remoto.rechazo
import predicont.espoch.pantallas.ReglaPantallas
import predicont.espoch.pantallas.comun.Texto

class AccesoViewModelTest {

    @get:Rule
    val regla = ReglaPantallas()

    private val tokens = Tokens("acceso", "renovacion")
    private val enviados = mutableListOf<Credenciales>()
    private val api = ApiDePrueba()
    private val sesion = SesionRepositorio(api, Consultas { true }, AlmacenEnMemoria(), alCerrar = {})
    private val viewModel by lazy { AccesoViewModel(sesion) }

    private val estado get() = viewModel.estado.value

    private fun contesta(respuesta: suspend () -> Tokens) {
        api.alIniciar = {
            enviados += it
            respuesta()
        }
    }

    private fun entrar(usuario: String = "ana", clave: String = "clave") {
        viewModel.usuario = usuario
        viewModel.clave = clave
        viewModel.entrar()
    }

    private fun comprobarEscrito(usuario: String, clave: String) =
        assertEquals(usuario to clave, viewModel.usuario to viewModel.clave)

    @Test
    fun `si falta un dato no envia nada y dice cual`() {
        contesta { tokens }
        val faltaUsuario = Texto.Propio(R.string.inicio_falta_usuario)
        val faltaClave = Texto.Propio(R.string.inicio_falta_clave)

        entrar(usuario = "  ")
        assertEquals(EstadoAcceso(errorUsuario = faltaUsuario), estado)
        entrar(clave = "")
        assertEquals(EstadoAcceso(errorClave = faltaClave), estado)
        entrar(usuario = "", clave = "")
        assertEquals(EstadoAcceso(errorUsuario = faltaUsuario, errorClave = faltaClave), estado)

        assertTrue(enviados.isEmpty())
    }

    @Test
    fun `con los datos correctos abre la sesion y borra lo escrito`() {
        contesta { tokens }

        entrar(clave = " con espacios ")

        assertEquals(" con espacios ", enviados.single().clave)
        assertEquals(EstadoSesion.Abierta(tokens), sesion.estado.value)
        assertEquals(EstadoAcceso(), estado)
        comprobarEscrito("", "")
    }

    @Test
    fun `con datos incorrectos lo dice y deja corregir`() {
        contesta { throw rechazo(401, """{"detail": "No active account found"}""") }

        entrar()

        assertEquals(EstadoAcceso(mensaje = Texto.Propio(R.string.inicio_credenciales)), estado)
        comprobarEscrito("ana", "clave")
    }

    /** CP-26. La contraseña temporal se conserva en memoria para "Crea tu contraseña" (HU-35). */
    @Test
    fun `con la contrasena temporal abre Crea tu contrasena una sola vez`() {
        contesta { throw rechazo(403, """{"detail": "Tu contraseña es temporal."}""") }

        entrar()

        assertEquals(EstadoAcceso(claveTemporal = true), estado)
        comprobarEscrito("ana", "clave")
        assertEquals(EstadoSesion.Cerrada(), sesion.estado.value)

        viewModel.alAbrirCrearClave()
        assertEquals("Al volver con el atrás no se abre otra vez", EstadoAcceso(), estado)
        comprobarEscrito("ana", "clave")
    }

    @Test
    fun `al volver con un aviso lo muestra y pide otra vez la contrasena`() {
        contesta { throw rechazo(403) }
        entrar()
        viewModel.alAbrirCrearClave()
        val aviso = Texto.DeLaApi("Tu contraseña ya no es temporal.")

        viewModel.volverAlInicio(aviso)

        assertEquals(EstadoAcceso(mensaje = aviso), estado)
        comprobarEscrito("ana", "")
    }

    @Test
    fun `un 400 sale debajo de su campo`() {
        contesta { throw rechazo(400, """{"password": ["Este campo no puede estar en blanco."]}""") }

        entrar(clave = "   ")

        assertEquals(EstadoAcceso(errorClave = Texto.DeLaApi("Este campo no puede estar en blanco.")), estado)
    }

    @Test
    fun `dos toques envian una sola vez`() {
        val respuesta = CompletableDeferred<Tokens>()
        contesta { respuesta.await() }

        entrar()
        viewModel.entrar()

        assertEquals(EstadoAcceso(enviando = true), estado)
        assertEquals(1, enviados.size)
        respuesta.complete(tokens)
        assertEquals(EstadoAcceso(), estado)
    }

    @Test
    fun `si la API cerro la sesion lo avisa hasta volver a entrar`() {
        contesta { tokens }
        sesion.guardar(tokens)
        assertEquals(EstadoAcceso(), estado)

        sesion.cerrarPorLaApi(tokens)
        assertEquals(EstadoAcceso(mensaje = Texto.Propio(R.string.sesion_cerrada)), estado)

        entrar()
        assertEquals(EstadoAcceso(), estado)
        sesion.cerrar()
        assertEquals(EstadoAcceso(), estado)
    }
}
