package predicont.espoch.datos.remoto

import java.io.IOException
import kotlin.time.Duration
import kotlin.time.Duration.Companion.milliseconds
import kotlin.time.Duration.Companion.seconds
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.TestScope
import kotlinx.coroutines.test.advanceTimeBy
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import okhttp3.Interceptor
import okhttp3.OkHttpClient
import okhttp3.Protocol
import okhttp3.Request
import okhttp3.Response
import okhttp3.ResponseBody.Companion.toResponseBody
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/** El aviso de "el servidor está iniciando". Usa un reloj simulado: no espera de verdad. */
@OptIn(ExperimentalCoroutinesApi::class)
class AvisoServidorTest {

    /** Hace una consulta que tarda [demora]. [antesDeTerminar] se ejecuta justo antes de la respuesta. */
    private fun TestScope.consultar(
        aviso: AvisoServidor,
        demora: Duration,
        falla: Boolean = false,
        antesDeTerminar: () -> Unit,
    ) {
        val servidor = Interceptor { chain ->
            avanzar(demora)
            antesDeTerminar()
            if (falla) throw IOException("Sin respuesta")
            Response.Builder().request(chain.request()).protocol(Protocol.HTTP_1_1)
                .code(200).message("OK").body("".toResponseBody()).build()
        }
        val cliente = OkHttpClient.Builder().addInterceptor(aviso).addInterceptor(servidor).build()
        val pedido = Request.Builder().url("http://servidor/").build()
        try {
            cliente.newCall(pedido).execute().close()
        } catch (error: IOException) {
            assertTrue(falla)
        }
        runCurrent()
    }

    private fun TestScope.avanzar(tiempo: Duration) {
        advanceTimeBy(tiempo)
        runCurrent()
    }

    @Test
    fun `una respuesta rapida no muestra el aviso`() = runTest {
        val aviso = AvisoServidor(backgroundScope)

        consultar(aviso, 4_999.milliseconds) { assertFalse(aviso.demora.value) }

        avanzar(60.seconds)
        assertFalse(aviso.demora.value)
    }

    @Test
    fun `a los cinco segundos avisa y al responder se quita`() = runTest {
        val aviso = AvisoServidor(backgroundScope)

        consultar(aviso, 5.seconds) { assertTrue(aviso.demora.value) }

        assertFalse(aviso.demora.value)
    }

    @Test
    fun `si la consulta falla el aviso tambien se quita`() = runTest {
        val aviso = AvisoServidor(backgroundScope)

        consultar(aviso, 90.seconds, falla = true) { assertTrue(aviso.demora.value) }

        assertFalse(aviso.demora.value)
    }

    @Test
    fun `con dos consultas el aviso se quita cuando termina la ultima`() = runTest {
        val aviso = AvisoServidor(backgroundScope)

        consultar(aviso, 6.seconds) {
            consultar(aviso, 6.seconds) { assertTrue(aviso.demora.value) }
            assertTrue(aviso.demora.value)
        }

        assertFalse(aviso.demora.value)
    }

    @Test
    fun `cada respuesta se espera hasta 90 segundos`() {
        assertEquals(90_000, crearClienteHttp().readTimeoutMillis)
    }
}
