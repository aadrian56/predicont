package predicont.espoch.datos.remoto

import java.io.IOException
import kotlinx.serialization.SerializationException
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import predicont.espoch.datos.Respuesta
import retrofit2.HttpException

/** Hace una consulta y convierte lo que pase en una [Respuesta]. */
class Consultas(private val hayInternet: () -> Boolean) {

    suspend fun <T> consultar(llamada: suspend () -> T): Respuesta<T> =
        try {
            Respuesta.Exito(llamada())
        } catch (error: HttpException) {
            rechazada(error)
        } catch (error: SerializationException) {
            // El servidor contestó bien, pero los datos no son los que espera la app.
            Respuesta.Rechazada(200)
        } catch (error: IOException) {
            if (hayInternet()) Respuesta.SinRespuesta else Respuesta.SinInternet
        }

    /** Desde el código 500 falló el servidor, y lo que envía no es un texto para el usuario. */
    private fun rechazada(error: HttpException): Respuesta.Rechazada {
        if (error.code() >= 500) return Respuesta.Rechazada(error.code())

        val cuerpo = leerObjeto(error.response()?.errorBody()?.string().orEmpty())
        return Respuesta.Rechazada(
            codigo = error.code(),
            motivo = texto(cuerpo["detail"]).orEmpty(),
            motivosPorCampo = cuerpo.mapValues { textos(it.value) }.filterValues { it.isNotEmpty() },
        )
    }

    /** Si la respuesta no es un objeto JSON, por ejemplo una página web, no hay motivos que leer. */
    private fun leerObjeto(cuerpo: String): Map<String, JsonElement> =
        try {
            formatoJson.parseToJsonElement(cuerpo) as? JsonObject ?: emptyMap()
        } catch (error: SerializationException) {
            emptyMap()
        }

    private fun texto(valor: JsonElement?): String? =
        (valor as? JsonPrimitive)?.takeIf { it.isString }?.content

    /** La API envía los motivos de un campo como una lista de textos. Lo demás se ignora. */
    private fun textos(valor: JsonElement): List<String> =
        (valor as? JsonArray)?.mapNotNull { texto(it) }.orEmpty()
}
