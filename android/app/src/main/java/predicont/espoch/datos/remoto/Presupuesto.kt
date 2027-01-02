package predicont.espoch.datos.remoto

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

/** Lo que se venderá en cada periodo, línea por línea, de `GET /api/empresas/{id}/presupuesto/`. */
@Serializable
data class Presupuesto(
    @SerialName("porcentaje_contado") val porcentajeContado: Decimal?,
    /** Lo primero que falta. Sin un precio, los montos llegan en `null`. */
    val mensaje: String?,
    val periodos: List<PeriodoPresupuesto>,
)

@Serializable
data class PeriodoPresupuesto(
    val numero: Int,
    val etiqueta: String,
    /** Vacía si la proyección no tiene reparto: [Presupuesto.mensaje] dice por qué. */
    val lineas: List<LineaPresupuesto>,
    val total: Montos,
)

/** Un producto, o la categoría si no tiene productos. */
@Serializable
data class LineaPresupuesto(
    @SerialName("categoria_id") val categoriaId: Long,
    val categoria: String,
    @SerialName("producto_id") val productoId: Long?,
    val producto: String?,
    /** De 0 a 1. La de un producto es dentro de su categoría. */
    val participacion: Decimal,
    val unidades: Long,
    @SerialName("ventas_brutas") val ventasBrutas: Decimal?,
    val descuento: Decimal?,
)
