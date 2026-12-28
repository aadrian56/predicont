package predicont.espoch.datos.remoto

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

/** Una empresa de la lista de `GET /api/empresas/`. */
@Serializable
data class Empresa(
    val id: Long,
    val nombre: String,
    @SerialName("unidad_medida") val unidadMedida: String,
    val moneda: String,
    @SerialName("tipo_periodo") val tipoPeriodo: String,
    @SerialName("tiene_proyeccion") val tieneProyeccion: Boolean,
)
