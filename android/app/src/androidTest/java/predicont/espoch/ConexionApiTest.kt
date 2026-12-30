package predicont.espoch

import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import predicont.espoch.datos.EmpresaRepositorio
import predicont.espoch.datos.Respuesta
import predicont.espoch.datos.SesionRepositorio
import predicont.espoch.datos.UltimosDatos
import predicont.espoch.datos.local.DatosCifrados
import predicont.espoch.datos.local.SesionCifrada
import predicont.espoch.datos.remoto.Consultas
import predicont.espoch.datos.remoto.crearApi
import predicont.espoch.datos.remoto.crearClienteHttp

/**
 * Consulta a la API real desde el teléfono. Necesita el servidor local encendido y
 * `adb reverse tcp:8000 tcp:8000`. No usa la sesión de la app: la API contesta 401, y con eso se
 * sabe que la app la alcanzó.
 */
@RunWith(AndroidJUnit4::class)
class ConexionApiTest {

    private val api = crearApi(BuildConfig.URL_API, crearClienteHttp())
    private val consultas = Consultas { true }
    private val contexto = InstrumentationRegistry.getInstrumentation().targetContext
    private val ultimosDatos = UltimosDatos(DatosCifrados(contexto, "datos_prueba"))

    private fun comprobar401(respuesta: Respuesta<*>) {
        assertTrue("Se esperaba un 401 y llegó: $respuesta", respuesta is Respuesta.Rechazada)
        assertEquals(401, (respuesta as Respuesta.Rechazada).codigo)
    }

    @Test
    fun sinSesionLaApiContesta401() = runBlocking {
        comprobar401(EmpresaRepositorio(api, consultas, ultimosDatos).empresas())
    }

    @Test
    fun conDatosIncorrectosLaApiContesta401() = runBlocking {
        val sesion = SesionRepositorio(api, consultas, SesionCifrada(contexto, "sesion_prueba"), alCerrar = {})

        comprobar401(sesion.iniciar("usuario-que-no-existe", "clave"))
    }
}
