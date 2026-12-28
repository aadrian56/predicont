package predicont.espoch

import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import predicont.espoch.datos.Respuesta

/**
 * Consulta a la API real desde el teléfono. Necesita el servidor local encendido y
 * `adb reverse tcp:8000 tcp:8000`. Sin sesión, la API contesta 401: si llega, la app la alcanzó.
 */
@RunWith(AndroidJUnit4::class)
class ConexionApiTest {

    @Test
    fun sinSesionLaApiContesta401() = runBlocking {
        val contexto = InstrumentationRegistry.getInstrumentation().targetContext
        val app = contexto.applicationContext as PredicontApp

        val respuesta = app.contenedor.empresaRepositorio.empresas()

        assertTrue("Se esperaba un 401 y llegó: $respuesta", respuesta is Respuesta.Rechazada)
        assertEquals(401, (respuesta as Respuesta.Rechazada).codigo)
    }
}
