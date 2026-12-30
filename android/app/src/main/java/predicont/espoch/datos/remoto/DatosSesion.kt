package predicont.espoch.datos.remoto

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

/** Lo que recibe `POST /api/sesion/`. */
@Serializable
class Credenciales(
    @SerialName("username") val usuario: String,
    @SerialName("password") val clave: String,
)

/** Lo que recibe `POST /api/sesion/clave/`: la contraseña temporal y la que la reemplaza. */
@Serializable
class ClaveNueva(
    @SerialName("username") val usuario: String,
    @SerialName("password") val temporal: String,
    val nueva: String,
)

/** Lo que recibe `POST /api/sesion/renovar/`. */
@Serializable
class Renovacion(@SerialName("refresh") val tokenRenovacion: String)

/** Lo que entregan las tres. El token de acceso dura 30 minutos y el de renovación, 30 días. */
@Serializable
data class Tokens(
    @SerialName("access") val acceso: String,
    @SerialName("refresh") val renovacion: String,
) {
    /** Sin los valores, para que no lleguen al registro (log) por descuido. */
    override fun toString() = "Tokens(ocultos)"
}
