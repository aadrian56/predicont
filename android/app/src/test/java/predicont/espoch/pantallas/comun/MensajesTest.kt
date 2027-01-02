package predicont.espoch.pantallas.comun

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test
import predicont.espoch.R
import predicont.espoch.datos.Respuesta

/** Cada caso de la tabla "Qué hace la app en cada caso" de HU-20. */
class MensajesTest {

    private fun comprobar(texto: Int, respuesta: Respuesta<*>, alIniciarSesion: Boolean = false) =
        assertEquals(Texto.Propio(texto), mensaje(respuesta, alIniciarSesion))

    @Test
    fun `sin error no hay mensaje`() = assertNull(mensaje(Respuesta.Exito("datos")))

    @Test
    fun `sin internet y sin respuesta del servidor son mensajes distintos`() {
        comprobar(R.string.error_sin_internet, Respuesta.SinInternet)
        comprobar(R.string.error_sin_respuesta, Respuesta.SinRespuesta)
    }

    @Test
    fun `un 401 significa otra cosa al iniciar sesion que en una consulta`() {
        val ingles = Respuesta.Rechazada(401, "No active account found with the given credentials")

        comprobar(R.string.inicio_credenciales, ingles, alIniciarSesion = true)
        comprobar(R.string.sesion_cerrada, ingles)
    }

    @Test
    fun `un 403, un 404 y un 429 muestran el motivo de la API`() {
        for (codigo in listOf(403, 404, 429)) {
            val respuesta = Respuesta.Rechazada(codigo, "Motivo de la API.")

            assertEquals(Texto.DeLaApi("Motivo de la API."), mensaje(respuesta, alIniciarSesion = true))
        }
    }

    @Test
    fun `una falla del servidor o algo que no se entiende tienen un mensaje general`() {
        for (codigo in listOf(500, 503, 200, 400, 403, 404)) {
            comprobar(R.string.error_servidor, Respuesta.Rechazada(codigo))
        }
    }
}
