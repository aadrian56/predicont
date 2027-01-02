package predicont.espoch.datos.remoto

import kotlin.time.Duration.Companion.seconds
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.awaitCancellation
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import okhttp3.Interceptor
import okhttp3.Response

/**
 * Dice cuándo el servidor está tardando. El plan gratis lo detiene si nadie lo usa, y la primera
 * consulta tiene que esperar a que vuelva: cerca de un minuto.
 */
class AvisoServidor(private val ambito: CoroutineScope) : Interceptor {

    private val lentas = MutableStateFlow(0)

    /** Verdadero mientras alguna consulta lleve más de 5 segundos sin respuesta. */
    val demora: StateFlow<Boolean> =
        lentas.map { it > 0 }.stateIn(ambito, SharingStarted.Eagerly, initialValue = false)

    override fun intercept(chain: Interceptor.Chain): Response {
        val reloj = ambito.launch {
            delay(5.seconds)
            lentas.update { it + 1 }
            try {
                awaitCancellation()
            } finally {
                lentas.update { it - 1 }
            }
        }
        try {
            return chain.proceed(chain.request())
        } finally {
            reloj.cancel()
        }
    }
}
