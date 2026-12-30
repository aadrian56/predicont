package predicont.espoch.pantallas.comun

import java.time.Instant
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import predicont.espoch.R
import predicont.espoch.datos.Respuesta

/** El botón "Reintentar": no está, se puede tocar, o ya se tocó y se espera la respuesta. */
enum class Reintento { NO, LISTO, ESPERANDO }

/** Por qué no se ven los datos de hoy y de cuándo son los que se ven. */
data class Aviso(
    val titulo: Texto?,
    val detalle: Texto,
    val reintento: Reintento,
    val sinInternet: Boolean = false,
) {
    /** El aviso sigue hasta que llega la respuesta: así la pantalla no salta. */
    fun mientrasConsulta(): Aviso =
        if (reintento == Reintento.LISTO) copy(reintento = Reintento.ESPERANDO) else this
}

/** Cuánto se espera antes de decir de cuándo son los datos que se ven, en milisegundos. */
const val ESPERA_DEL_AVISO = 5_000L

/** Los rechazos que no se arreglan reintentando. Los explica [mensaje]. */
private val SIN_REINTENTO = setOf(401, 403, 404, 429)

/**
 * El aviso de una consulta que falló, o `null` si no falló o si reintentar no sirve. [fecha]: la de los
 * datos que se ven, en milisegundos; `null` si no hay nada guardado.
 */
fun avisoDe(respuesta: Respuesta<*>, fecha: Long?, llegoUnaParte: Boolean = false): Aviso? {
    val titulo = when (respuesta) {
        is Respuesta.Exito -> return null
        Respuesta.SinInternet -> R.string.aviso_sin_internet
        Respuesta.SinRespuesta -> R.string.aviso_sin_respuesta
        is Respuesta.Rechazada -> if (respuesta.codigo in SIN_REINTENTO) return null else R.string.aviso_servidor
    }
    val detalle = when {
        fecha != null -> ultimosDatos(fecha)
        llegoUnaParte -> Texto.Propio(R.string.aviso_falta_una_parte)
        else -> Texto.Propio(R.string.aviso_sin_datos)
    }
    return Aviso(Texto.Propio(titulo), detalle, Reintento.LISTO, respuesta == Respuesta.SinInternet)
}

/** Mientras el servidor tarda: todavía no falló, pero lo que se ve es de antes. */
fun avisoDeEspera(fecha: Long) = Aviso(titulo = null, ultimosDatos(fecha), Reintento.NO)

private val DIA = DateTimeFormatter.ofPattern("dd/MM/uuuu")
private val HORA = DateTimeFormatter.ofPattern("HH:mm")

private fun ultimosDatos(fecha: Long): Texto {
    val local = Instant.ofEpochMilli(fecha).atZone(ZoneId.systemDefault())
    return Texto.Propio(R.string.aviso_ultimos_datos, listOf(DIA.format(local), HORA.format(local)))
}
