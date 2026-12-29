package predicont.espoch.pantallas.comun

import android.content.Context
import android.widget.TextView
import androidx.annotation.StringRes
import androidx.core.view.isVisible
import com.google.android.material.textfield.TextInputLayout
import predicont.espoch.R
import predicont.espoch.datos.Respuesta

/** Un texto para mostrar: uno de la app o el que envió la API. */
sealed interface Texto {

    /** [datos] completa los espacios del texto, como los periodos en "De %1$s a %2$s". */
    data class Propio(@param:StringRes val id: Int, val datos: List<String> = emptyList()) : Texto

    data class DeLaApi(val valor: String) : Texto
}

fun Context.leer(texto: Texto): String = when (texto) {
    is Texto.Propio ->
        if (texto.datos.isEmpty()) getString(texto.id) else getString(texto.id, *texto.datos.toTypedArray())
    is Texto.DeLaApi -> texto.valor
}

/** Escribe el texto en la vista. Si no hay, la oculta. */
fun TextView.mostrar(texto: Texto?) {
    text = texto?.let { context.leer(it) }
    isVisible = texto != null
}

/** Pone el error debajo del campo. Si no hay, devuelve también el lugar que ocupaba. */
fun TextInputLayout.mostrarError(texto: Texto?) {
    error = texto?.let { context.leer(it) }
    isErrorEnabled = texto != null
}

/** Los rechazos que la API explica con un motivo escrito para la persona. */
private val CON_MOTIVO = setOf(403, 404, 429)

/**
 * El mensaje de cada error, igual en toda la app. Un 401 significa dos cosas: con
 * [alIniciarSesion], que los datos no son correctos; en una consulta, que la sesión se cerró.
 */
fun mensaje(respuesta: Respuesta<*>, alIniciarSesion: Boolean = false): Texto? = when (respuesta) {
    is Respuesta.Exito -> null
    Respuesta.SinInternet -> Texto.Propio(R.string.error_sin_internet)
    Respuesta.SinRespuesta -> Texto.Propio(R.string.error_sin_respuesta)
    is Respuesta.Rechazada -> when {
        respuesta.codigo == 401 && alIniciarSesion -> Texto.Propio(R.string.inicio_credenciales)
        respuesta.codigo == 401 -> Texto.Propio(R.string.sesion_cerrada)
        respuesta.codigo in CON_MOTIVO && respuesta.motivo.isNotEmpty() -> Texto.DeLaApi(respuesta.motivo)
        else -> Texto.Propio(R.string.error_servidor)
    }
}
