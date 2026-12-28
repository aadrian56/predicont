package predicont.espoch.datos

/** Lo que devuelve cualquier consulta a la API. Las pantallas nunca reciben una excepción. */
sealed interface Respuesta<out T> {

    data class Exito<T>(val datos: T) : Respuesta<T>

    /**
     * El servidor contestó, pero no entregó los datos. [motivo] viene de `detail`, y
     * [motivosPorCampo], de los campos con error. Los dos llegan vacíos si el servidor falló o si
     * no se entiende lo que envió.
     */
    data class Rechazada(
        val codigo: Int,
        val motivo: String = "",
        val motivosPorCampo: Map<String, List<String>> = emptyMap(),
    ) : Respuesta<Nothing>

    /** El teléfono no tiene conexión a internet. */
    data object SinInternet : Respuesta<Nothing>

    /** Hay internet, pero el servidor está apagado o no contestó a tiempo. */
    data object SinRespuesta : Respuesta<Nothing>
}
