package predicont.espoch.datos.remoto

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

/** Las categorías de una empresa y lo que ya vendió, de `GET /api/empresas/{id}/datos/`. */
@Serializable
data class DatosEmpresa(
    /** Su orden decide el color de cada una en toda la app. */
    val categorias: List<Categoria>,
    val historial: List<PeriodoVendido>,
)

@Serializable
data class Categoria(val id: Long, val nombre: String, val productos: List<Producto>)

@Serializable
data class Producto(val id: Long, val nombre: String)

@Serializable
data class PeriodoVendido(
    val numero: Int,
    val etiqueta: String,
    @SerialName("total_unidades") val totalUnidades: Long,
    val lineas: List<LineaVendida>,
)

/** Lo vendido de un producto, o de la categoría si [productoId] es `null`. */
@Serializable
data class LineaVendida(
    @SerialName("categoria_id") val categoriaId: Long,
    @SerialName("producto_id") val productoId: Long?,
    val unidades: Long?,
)
