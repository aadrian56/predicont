package predicont.espoch.pantallas.sesion

import java.io.IOException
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
import predicont.espoch.datos.remoto.ClaveNueva
import predicont.espoch.datos.remoto.Consultas
import predicont.espoch.datos.remoto.Tokens
import predicont.espoch.datos.remoto.rechazo
import predicont.espoch.pantallas.ReglaPantallas
import predicont.espoch.pantallas.comun.Texto
import predicont.espoch.pantallas.sesion.ReglaClave.IGUALES
import predicont.espoch.pantallas.sesion.ReglaClave.LARGO
import predicont.espoch.pantallas.sesion.ReglaClave.NO_SOLO_NUMEROS

class CrearClaveViewModelTest {

    @get:Rule
    val regla = ReglaPantallas()

    private val tokens = Tokens("acceso", "renovacion")
    private val enviados = mutableListOf<ClaveNueva>()
    private var hayInternet = true
    private val api = ApiDePrueba()
    private val sesion = SesionRepositorio(api, Consultas { hayInternet }, AlmacenEnMemoria(), alCerrar = {})
    private val viewModel = CrearClaveViewModel(sesion)

    private val todas = setOf(LARGO, NO_SOLO_NUMEROS, IGUALES)
    private val estado get() = viewModel.estado.value

    private fun contesta(respuesta: suspend () -> Tokens) {
        api.alCrearClave = {
            enviados += it
            respuesta()
        }
    }

    private fun guardar(nueva: String = "nueva-larga", repetida: String = nueva) {
        viewModel.escribir(nueva, repetida)
        viewModel.guardar("ana", "temporal")
    }

    /** Sigue en la pantalla, con lo escrito, y se puede volver a intentar. */
    private fun comprobarSigue(esperado: EstadoCrearClave) {
        assertEquals(esperado, estado)
        assertEquals("nueva-larga" to "nueva-larga", viewModel.nueva to viewModel.repetida)
        assertEquals(EstadoSesion.Cerrada(), sesion.estado.value)
    }

    @Test
    fun `las reglas se marcan al escribir`() {
        assertEquals(EstadoCrearClave(), estado)

        viewModel.escribir("abcdefg8", "")
        assertEquals(EstadoCrearClave(cumplidas = setOf(LARGO, NO_SOLO_NUMEROS)), estado)

        viewModel.escribir("abcdefg8", "abcdefg8")
        assertEquals(EstadoCrearClave(cumplidas = todas), estado)
    }

    /** CP-30, con una contraseña de 5 caracteres. */
    @Test
    fun `con 5 caracteres no envia nada y resalta la regla que falta`() {
        contesta { tokens }

        guardar("abcd5")

        assertEquals(EstadoCrearClave(cumplidas = setOf(NO_SOLO_NUMEROS, IGUALES), resaltarFaltan = true), estado)
        assertTrue(enviados.isEmpty())

        viewModel.escribir("abcde6", "abcd5")
        assertEquals("Al corregir ya no se resalta", EstadoCrearClave(cumplidas = setOf(NO_SOLO_NUMEROS)), estado)
    }

    @Test
    fun `sin escribir nada tampoco envia y resalta las tres`() {
        contesta { tokens }

        viewModel.guardar("ana", "temporal")

        assertEquals(EstadoCrearClave(resaltarFaltan = true), estado)
        assertTrue(enviados.isEmpty())
    }

    /** CP-30, repitiendo la temporal. */
    @Test
    fun `con la misma temporal muestra el motivo hasta que se corrige`() {
        val motivo = "La contraseña nueva no puede ser igual a la temporal."
        contesta { throw rechazo(400, """{"nueva": ["$motivo"]}""") }

        guardar()

        comprobarSigue(EstadoCrearClave(cumplidas = todas, errorNueva = Texto.DeLaApi(motivo)))

        viewModel.escribir("nueva-larga2", "nueva-larga")
        assertEquals(EstadoCrearClave(cumplidas = setOf(LARGO, NO_SOLO_NUMEROS)), estado)
    }

    @Test
    fun `si hay varios motivos sale uno por linea`() {
        contesta { throw rechazo(400, """{"nueva": ["Es muy corta.", "Es muy común."]}""") }

        guardar()

        val error = Texto.DeLaApi("Es muy corta.\nEs muy común.")
        comprobarSigue(EstadoCrearClave(cumplidas = todas, errorNueva = error))
    }

    /** CP-30, con una contraseña válida. */
    @Test
    fun `con una valida abre la sesion`() {
        contesta { tokens }

        guardar(" nueva larga ")

        val enviado = enviados.single()
        assertEquals("ana", enviado.usuario)
        assertEquals("temporal", enviado.temporal)
        assertEquals(" nueva larga ", enviado.nueva)
        assertEquals(EstadoSesion.Abierta(tokens), sesion.estado.value)
    }

    @Test
    fun `si la temporal no es correcta vuelve al inicio y lo explica`() {
        contesta { throw rechazo(401, """{"detail": "No active account found"}""") }

        guardar()

        val aviso = Texto.Propio(R.string.clave_temporal_no_sirve)
        comprobarSigue(EstadoCrearClave(cumplidas = todas, volverCon = aviso))
    }

    @Test
    fun `si la contrasena ya no es temporal vuelve al inicio con el motivo`() {
        contesta { throw rechazo(403, """{"detail": "Tu contraseña ya no es temporal."}""") }

        guardar()

        val aviso = Texto.DeLaApi("Tu contraseña ya no es temporal.")
        comprobarSigue(EstadoCrearClave(cumplidas = todas, volverCon = aviso))
    }

    @Test
    fun `con otro rechazo sigue en la pantalla con el mensaje`() {
        contesta { throw rechazo(429, """{"detail": "Espera un minuto."}""") }
        guardar()
        comprobarSigue(EstadoCrearClave(cumplidas = todas, mensaje = Texto.DeLaApi("Espera un minuto.")))

        for (codigo in listOf(400, 500)) {
            contesta { throw rechazo(codigo) }
            guardar()
            comprobarSigue(EstadoCrearClave(cumplidas = todas, mensaje = Texto.Propio(R.string.error_servidor)))
        }
    }

    @Test
    fun `sin internet o sin respuesta sigue en la pantalla con lo escrito`() {
        contesta { throw IOException() }
        guardar()
        comprobarSigue(EstadoCrearClave(cumplidas = todas, mensaje = Texto.Propio(R.string.error_sin_respuesta)))

        hayInternet = false
        guardar()
        comprobarSigue(EstadoCrearClave(cumplidas = todas, mensaje = Texto.Propio(R.string.error_sin_internet)))
    }

    @Test
    fun `dos toques envian una sola vez aunque se escriba mientras tanto`() {
        val respuesta = CompletableDeferred<Tokens>()
        contesta { respuesta.await() }

        guardar()
        viewModel.guardar("ana", "temporal")
        assertEquals(EstadoCrearClave(enviando = true, cumplidas = todas), estado)
        guardar("otra-distinta")

        assertEquals("nueva-larga", enviados.single().nueva)
        assertEquals(true, estado?.enviando)
        respuesta.complete(tokens)
        assertEquals(EstadoSesion.Abierta(tokens), sesion.estado.value)
    }
}
