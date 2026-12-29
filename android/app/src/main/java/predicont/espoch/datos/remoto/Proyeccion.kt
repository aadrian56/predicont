package predicont.espoch.datos.remoto

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

/** Cómo se calcularon las unidades, de `GET /api/empresas/{id}/proyeccion/`. */
@Serializable
data class Proyeccion(
    val n: Int,
    @SerialName("suma_x") val sumaX: Decimal,
    @SerialName("suma_y") val sumaY: Decimal,
    @SerialName("suma_x2") val sumaX2: Decimal,
    @SerialName("suma_xy") val sumaXY: Decimal,
    val a: Decimal,
    val b: Decimal,
    /** El mismo texto que muestra la web. */
    val ecuacion: String,
    val r2: Decimal?,
    /** ALTA, MEDIA, BAJA o NO_APLICA. En `null`, hay que proyectar otra vez en la web. */
    val confiabilidad: String?,
    val periodos: List<PeriodoProyectado>,
    val tendencia: List<PeriodoTendencia>,
)

@Serializable
data class PeriodoProyectado(val numero: Int, val etiqueta: String, val unidades: Long)

/** Un periodo vendido: sus unidades y lo que marcaba la recta, que puede ser negativo. */
@Serializable
data class PeriodoTendencia(val numero: Int, val etiqueta: String, val unidades: Long, val tendencia: Long)
