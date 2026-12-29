package predicont.espoch.datos.remoto

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

/** El presupuesto de una empresa en un vistazo, de `GET /api/empresas/{id}/resumen/`. */
@Serializable
data class Resumen(
    @SerialName("pendiente_recalculo") val pendienteRecalculo: Boolean,
    /** Lo primero que falta, por ejemplo un precio. Entonces los montos llegan en `null`. */
    val mensaje: String?,
    val periodos: List<PeriodoResumen>,
    val totales: Montos,
    val indicadores: Indicadores,
)

@Serializable
data class PeriodoResumen(
    val etiqueta: String,
    val unidades: Long,
    @SerialName("ventas_netas") val ventasNetas: Decimal?,
)

/** Las unidades y los montos de un periodo, o de todos. */
@Serializable
data class Montos(
    val unidades: Long,
    @SerialName("ventas_brutas") val ventasBrutas: Decimal?,
    val descuento: Decimal?,
    @SerialName("ventas_netas") val ventasNetas: Decimal?,
    val contado: Decimal?,
    val credito: Decimal?,
)

@Serializable
data class Indicadores(
    @SerialName("precio_promedio") val precioPromedio: Decimal?,
    /** Porcentaje, del primer al último periodo proyectado. Con un solo periodo no hay. */
    @SerialName("crecimiento_ventas_netas") val crecimientoVentasNetas: Decimal?,
    @SerialName("porcentaje_descuento") val porcentajeDescuento: Decimal?,
    @SerialName("categoria_lider") val categoriaLider: String?,
)
