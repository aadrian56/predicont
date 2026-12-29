package predicont.espoch.pantallas.detalle

import androidx.annotation.StringRes
import kotlin.math.abs
import kotlin.math.sign
import predicont.espoch.R
import predicont.espoch.datos.remoto.Categoria
import predicont.espoch.datos.remoto.DatosEmpresa
import predicont.espoch.datos.remoto.Empresa
import predicont.espoch.datos.remoto.PeriodoPresupuesto
import predicont.espoch.datos.remoto.PeriodoVendido
import predicont.espoch.datos.remoto.Presupuesto
import predicont.espoch.pantallas.comun.Diferencia
import predicont.espoch.pantallas.comun.Texto
import predicont.espoch.pantallas.comun.conMoneda
import predicont.espoch.pantallas.comun.descuentoDe
import predicont.espoch.pantallas.comun.diferencia
import predicont.espoch.pantallas.comun.entero
import predicont.espoch.pantallas.comun.parteDelTotal
import predicont.espoch.pantallas.comun.unidades
import predicont.espoch.pantallas.comun.unidadesDe
import predicont.espoch.pantallas.comun.ventasBrutasDe
import predicont.espoch.pantallas.comun.yaVendidos

// Qué se dibuja y qué se lee en la pestaña del detalle. Son funciones puras: no usan vistas.

/** Desde este lugar, contando desde 0, las categorías van juntas en las barras, como "Otras". */
const val PRIMERA_DE_OTRAS = 5

// Las barras

/** Lo de una categoría en una barra. [posicion] decide su color; sin ella no hay reparto y es el total. */
data class Tramo(val posicion: Int?, val unidades: Long)

/** La barra de un periodo. Sus tramos van de abajo hacia arriba. */
data class Columna(
    val numero: Int,
    val etiqueta: String,
    val unidades: Long,
    val porVender: Boolean,
    val tramos: List<Tramo>,
) {
    /** Lo que dice el lector de pantalla: "Marzo, 1 300 cajas, por vender". */
    fun leida(unidad: String): Texto = Texto.Propio(
        if (porVender) R.string.detalle_barra_por_vender else R.string.detalle_barra_vendida,
        listOf(etiqueta, unidades(unidades, unidad)),
    )
}

/** Una barra por periodo: primero los vendidos y después los que están por vender. */
fun columnas(datos: DatosEmpresa, presupuesto: Presupuesto): List<Columna> {
    fun tramos(total: Long, unidadesDe: (Categoria) -> Long?): List<Tramo> {
        val porCategoria = datos.categorias.mapIndexedNotNull { i, categoria ->
            unidadesDe(categoria)?.let { Tramo(i.coerceAtMost(PRIMERA_DE_OTRAS), it) }
        }
        if (porCategoria.isEmpty()) return listOf(Tramo(null, total))
        return porCategoria.groupBy { it.posicion }.map { (posicion, juntas) -> Tramo(posicion, juntas.sumOf { it.unidades }) }
    }

    return yaVendidos(datos, presupuesto).map { periodo ->
        val total = periodo.totalUnidades
        Columna(periodo.numero, periodo.etiqueta, total, false, tramos(total) { periodo.unidadesDe(it.id, null) })
    } + presupuesto.periodos.map { periodo ->
        val total = periodo.total.unidades
        Columna(periodo.numero, periodo.etiqueta, total, true, tramos(total) { periodo.unidadesDe(it.id, null) })
    }
}

/** El periodo elegido o, si no hay o ya no existe, el primero por vender. */
fun elegida(columnas: List<Columna>, numero: Int?): Columna =
    columnas.find { it.numero == numero } ?: columnas.first { it.porVender }

/** El nombre de cada color de las barras. El de "Otras" es `null`. */
fun leyenda(datos: DatosEmpresa): List<String?> {
    val nombres = datos.categorias.map { it.nombre }
    return nombres.take(PRIMERA_DE_OTRAS) + if (nombres.size > PRIMERA_DE_OTRAS) listOf(null) else emptyList()
}

// El detalle de un periodo

/** Un periodo ya vendido no lleva dinero, diferencias ni aviso. */
data class DetallePeriodo(
    val etiqueta: String,
    val porVender: Boolean,
    val unidades: String,
    /** Con el último periodo vendido. */
    val diferencia: Diferencia?,
    val ventasBrutas: Texto?,
    /** Solo si lo tiene. */
    val descuento: Texto?,
    /** Lo que falta para tener el reparto o el dinero, según la API. */
    val aviso: Texto?,
    val categorias: List<FilaCategoria>,
)

data class FilaCategoria(
    val nombre: String,
    val posicion: Int,
    /** "12 %" del total del periodo. */
    val parte: String,
    val masDinero: Boolean,
    val unidades: String,
    val diferencia: Diferencia?,
    val ventasBrutas: String?,
    val descuento: Texto?,
    val productos: List<FilaProducto>,
)

data class FilaProducto(
    val nombre: String,
    /** "12 %" de su categoría. */
    val parte: String,
    /** Cuánto ocupa en la barra que reparte la categoría. */
    val peso: Long,
    val unidades: String,
    val diferencia: Diferencia?,
    val ventasBrutas: String?,
)

/** Todo lo que se lee del periodo [elegido], que tiene que existir. */
fun detalle(empresa: Empresa, datos: DatosEmpresa, presupuesto: Presupuesto, elegido: Int): DetallePeriodo {
    val vendidos = yaVendidos(datos, presupuesto)
    val porVender = presupuesto.periodos.find { it.numero == elegido }
    return if (porVender != null) {
        DetallePorVender(empresa, datos, porVender, vendidos.lastOrNull(), presupuesto.mensaje).armar()
    } else {
        detalleVendido(empresa, datos, vendidos.first { it.numero == elegido })
    }
}

private fun detalleVendido(empresa: Empresa, datos: DatosEmpresa, periodo: PeriodoVendido): DetallePeriodo {
    val categorias = datos.categorias.mapIndexed { posicion, categoria ->
        val total = periodo.unidadesDe(categoria.id, null)
        FilaCategoria(
            nombre = categoria.nombre,
            posicion = posicion,
            parte = parte(total, periodo.totalUnidades),
            masDinero = false,
            unidades = unidades(total, empresa.unidadMedida),
            diferencia = null,
            ventasBrutas = null,
            descuento = null,
            productos = categoria.productos.map { producto ->
                val cantidad = periodo.unidadesDe(categoria.id, producto.id)
                FilaProducto(
                    nombre = producto.nombre,
                    parte = parte(cantidad, total),
                    peso = cantidad ?: 0,
                    unidades = unidades(cantidad, empresa.unidadMedida),
                    diferencia = null,
                    ventasBrutas = null,
                )
            },
        )
    }
    val total = unidades(periodo.totalUnidades, empresa.unidadMedida)
    return DetallePeriodo(periodo.etiqueta, false, total, null, null, null, null, categorias)
}

/** Solo muestra las líneas que están en la proyección: lo agregado después sale cuando se proyecte otra vez. */
private class DetallePorVender(
    private val empresa: Empresa,
    private val datos: DatosEmpresa,
    private val periodo: PeriodoPresupuesto,
    private val ultimo: PeriodoVendido?,
    private val mensaje: String?,
) {
    private val masDinero = conMasDinero()

    fun armar(): DetallePeriodo {
        // Si solo falta el porcentaje de contado también llega un mensaje, pero aquí no se usa.
        val falta = periodo.lineas.isEmpty() || periodo.total.ventasBrutas == null
        return DetallePeriodo(
            etiqueta = periodo.etiqueta,
            porVender = true,
            unidades = unidades(periodo.total.unidades, empresa.unidadMedida),
            diferencia = comparar(null, null),
            ventasBrutas = Texto.Propio(R.string.detalle_ventas_brutas, listOf(dinero(null, null))),
            descuento = descuento(null),
            aviso = mensaje?.takeIf { falta }?.let { Texto.DeLaApi(it) },
            categorias = datos.categorias.mapIndexedNotNull(::fila),
        )
    }

    private fun fila(posicion: Int, categoria: Categoria): FilaCategoria? {
        val total = periodo.unidadesDe(categoria.id, null) ?: return null
        return FilaCategoria(
            nombre = categoria.nombre,
            posicion = posicion,
            parte = parte(total, periodo.total.unidades),
            masDinero = categoria.id == masDinero,
            unidades = unidades(total, empresa.unidadMedida),
            diferencia = comparar(categoria.id, null),
            ventasBrutas = dinero(categoria.id, null),
            descuento = descuento(categoria.id),
            productos = categoria.productos.mapNotNull { producto ->
                val cantidad = periodo.unidadesDe(categoria.id, producto.id) ?: return@mapNotNull null
                FilaProducto(
                    nombre = producto.nombre,
                    parte = parte(cantidad, total),
                    peso = cantidad,
                    unidades = unidades(cantidad, empresa.unidadMedida),
                    diferencia = comparar(categoria.id, producto.id),
                    ventasBrutas = dinero(categoria.id, producto.id),
                )
            },
        )
    }

    private fun comparar(categoriaId: Long?, productoId: Long?): Diferencia? = ultimo?.let {
        diferencia(periodo.unidadesDe(categoriaId, productoId), it.unidadesDe(categoriaId, productoId), it.etiqueta)
    }

    private fun dinero(categoriaId: Long?, productoId: Long?) =
        conMoneda(periodo.ventasBrutasDe(categoriaId, productoId), empresa.moneda)

    private fun descuento(categoriaId: Long?): Texto? = periodo.descuentoDe(categoriaId, null)
        ?.takeIf { it.signum() > 0 }
        ?.let { Texto.Propio(R.string.detalle_descuento, listOf(conMoneda(it, empresa.moneda))) }

    /**
     * La categoría con más ventas brutas. Si empatan, maxBy se queda con la primera, igual que la API. Si a una le
     * falta el dinero o todas están en 0, ninguna.
     */
    private fun conMasDinero(): Long? {
        val brutas = datos.categorias
            .filter { periodo.unidadesDe(it.id, null) != null }
            .map { it.id to (periodo.ventasBrutasDe(it.id, null) ?: return null) }
        return brutas.maxByOrNull { it.second }?.takeIf { it.second.signum() > 0 }?.first
    }
}

private fun parte(cantidad: Long?, total: Long?) = parteDelTotal(cantidad?.toBigDecimal(), total?.toBigDecimal())

/** La diferencia de un producto: "+6", "−6" o "Igual". */
fun corta(diferencia: Diferencia): Texto {
    val cantidad = listOf(entero(abs(diferencia.cantidad)))
    return when (diferencia.cantidad.sign) {
        1 -> Texto.Propio(R.string.detalle_corta_mas, cantidad)
        -1 -> Texto.Propio(R.string.detalle_corta_menos, cantidad)
        else -> Texto.Propio(R.string.detalle_corta_igual)
    }
}

// Las frases que cambian con el tipo de periodo

@StringRes
fun pregunta(tipo: String): Int = when (tipo) {
    "SEMANAL" -> R.string.detalle_cada_semana
    "MENSUAL" -> R.string.detalle_cada_mes
    "TRIMESTRAL" -> R.string.detalle_cada_trimestre
    "ANUAL" -> R.string.detalle_cada_anio
    else -> R.string.detalle_cada_periodo
}

@StringRes
fun indicacion(tipo: String): Int = when (tipo) {
    "SEMANAL" -> R.string.detalle_toca_semana
    "MENSUAL" -> R.string.detalle_toca_mes
    "TRIMESTRAL" -> R.string.detalle_toca_trimestre
    "ANUAL" -> R.string.detalle_toca_anio
    else -> R.string.detalle_toca_periodo
}
