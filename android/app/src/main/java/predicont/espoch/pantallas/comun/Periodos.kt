package predicont.espoch.pantallas.comun

import android.widget.TextView
import java.math.BigDecimal
import kotlin.math.sign
import predicont.espoch.R
import predicont.espoch.datos.remoto.DatosEmpresa
import predicont.espoch.datos.remoto.LineaPresupuesto
import predicont.espoch.datos.remoto.LineaVendida
import predicont.espoch.datos.remoto.PeriodoPresupuesto
import predicont.espoch.datos.remoto.PeriodoVendido
import predicont.espoch.datos.remoto.Presupuesto

// Lo vendido y lo que está por vender, para "Gráficos" y la pestaña del detalle. Las reglas están en
// HU-23, sección 5.

/**
 * Los periodos que se muestran como vendidos: solo los anteriores al primero por vender. Un periodo
 * que se registró después de proyectar sigue por vender hasta que se proyecte otra vez; así no sale
 * dos veces.
 */
fun yaVendidos(datos: DatosEmpresa, presupuesto: Presupuesto): List<PeriodoVendido> {
    val primeroPorVender = presupuesto.periodos.firstOrNull() ?: return datos.historial
    return datos.historial.filter { it.numero < primeroPorVender.numero }
}

/**
 * Las unidades del periodo: sin categoría, el total que entrega la API; con una categoría, la suma de
 * sus líneas; y con un producto, su línea. En `null` si no hay ningún dato, que no es lo mismo que 0.
 */
fun PeriodoVendido.unidadesDe(categoriaId: Long?, productoId: Long?): Long? {
    if (categoriaId == null) return totalUnidades
    return lineasDe(categoriaId, productoId).mapNotNull { it.unidades }.takeIf { it.isNotEmpty() }?.sum()
}

/** Igual que en un periodo vendido. */
fun PeriodoPresupuesto.unidadesDe(categoriaId: Long?, productoId: Long?): Long? {
    if (categoriaId == null) return total.unidades
    return lineasDe(categoriaId, productoId).map { it.unidades }.takeIf { it.isNotEmpty() }?.sum()
}

/** Como [unidadesDe], pero en dinero. También en `null` si le falta a una de las líneas que se suman. */
fun PeriodoPresupuesto.ventasBrutasDe(categoriaId: Long?, productoId: Long?): BigDecimal? {
    if (categoriaId == null) return total.ventasBrutas
    val lineas = lineasDe(categoriaId, productoId)
    if (lineas.isEmpty()) return null
    return lineas.sumOf { it.ventasBrutas ?: return null }
}

/** Como [ventasBrutasDe], pero de los descuentos. */
fun PeriodoPresupuesto.descuentoDe(categoriaId: Long?, productoId: Long?): BigDecimal? {
    if (categoriaId == null) return total.descuento
    val lineas = lineasDe(categoriaId, productoId)
    if (lineas.isEmpty()) return null
    return lineas.sumOf { it.descuento ?: return null }
}

/** Las líneas de una categoría: una por producto, o una sola si no tiene productos. */
private fun PeriodoVendido.lineasDe(categoriaId: Long, productoId: Long?): List<LineaVendida> =
    lineas.filter { it.categoriaId == categoriaId && (productoId == null || it.productoId == productoId) }

private fun PeriodoPresupuesto.lineasDe(categoriaId: Long, productoId: Long?): List<LineaPresupuesto> =
    lineas.filter { it.categoriaId == categoriaId && (productoId == null || it.productoId == productoId) }

/** Cuántas unidades más, o menos si es negativa, se venderán frente a un periodo ya vendido. */
data class Diferencia(val cantidad: Long, val etiquetaVendido: String) {

    /** "12 más que en marzo", "12 menos que en marzo" o "Igual que en marzo". */
    val texto: Texto
        get() {
            val periodo = etiquetaEnFrase(etiquetaVendido)
            return when (cantidad.sign) {
                1 -> Texto.Propio(R.string.diferencia_mas, listOf(entero(cantidad), periodo))
                -1 -> Texto.Propio(R.string.diferencia_menos, listOf(entero(-cantidad), periodo))
                else -> Texto.Propio(R.string.diferencia_igual, listOf(periodo))
            }
        }
}

/** La diferencia con el último periodo vendido, que se llama [etiqueta]. Si falta un dato, no hay. */
fun diferencia(porVender: Long?, vendido: Long?, etiqueta: String): Diferencia? =
    if (porVender == null || vendido == null) null else Diferencia(porVender - vendido, etiqueta)

/**
 * Escribe la diferencia: si sube, en verde y con la flecha hacia arriba; si baja, en rojo y con la
 * flecha hacia abajo. Si no hay, oculta la vista.
 */
fun TextView.mostrar(diferencia: Diferencia?) {
    val linea = diferencia?.let { TextoConFlecha(it.texto, sube = if (it.cantidad == 0L) null else it.cantidad > 0) }
    mostrar(linea, EstiloFlecha.TARJETA)
}
