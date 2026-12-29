package predicont.espoch.pantallas.graficos

import java.math.BigDecimal
import predicont.espoch.R
import predicont.espoch.datos.remoto.DatosEmpresa
import predicont.espoch.datos.remoto.Empresa
import predicont.espoch.datos.remoto.Presupuesto
import predicont.espoch.pantallas.comun.Texto
import predicont.espoch.pantallas.comun.conMoneda
import predicont.espoch.pantallas.comun.entero
import predicont.espoch.pantallas.comun.etiquetaEnFrase
import predicont.espoch.pantallas.comun.monto
import predicont.espoch.pantallas.comun.parteDelTotal
import predicont.espoch.pantallas.comun.unidades
import predicont.espoch.pantallas.comun.unidadesDe
import predicont.espoch.pantallas.comun.ventasBrutasDe

// Qué se dibuja y qué se lee en el círculo. Son funciones puras: el dibujo lo hace CirculoView.

/** Desde este lugar, contando desde 0, las categorías van juntas como "Otras". */
const val PRIMERA_DE_OTRAS = 5

/** Una categoría, un producto u "Otras". Es una parte del círculo y también una fila de su lista. */
data class Parte(
    /** En "Otras", `null`. */
    val categoriaId: Long?,
    /** Sin él, es la categoría completa. */
    val productoId: Long?,
    /** En "Otras", `null`. */
    val nombre: String?,
    /** El lugar de su categoría, que decide el color. */
    val posicion: Int,
    /** Unidades o dinero. */
    val valor: BigDecimal,
    /** "25 %" */
    val porcentaje: String,
    /** "20 cajas" o "1 234,50 USD" */
    val cantidad: String,
    val estado: Estado = Estado.EN_COLOR,
) {
    /** Con "Todo", cada una va en su color. Si hay algo elegido, lo demás queda en gris. */
    enum class Estado { EN_COLOR, ELEGIDA, EN_GRIS }
}

/** Lo que va en el hueco: el total con su unidad o, si hay algo elegido, su porcentaje y su nombre. */
data class Centro(val numero: String, val debajo: String)

data class Circulo(
    val titulo: Texto,
    val frase: Texto? = null,
    val centro: Centro? = null,
    val partes: List<Parte> = emptyList(),
    val filas: List<Parte> = emptyList(),
    /** Por qué no se puede dibujar. Va en lugar del círculo y de su lista. */
    val aviso: Texto? = null,
)

/**
 * El círculo de lo elegido, que ya debe estar vigente y tener reparto. Suma todos los periodos por vender, en
 * unidades o en dinero.
 */
fun circulo(
    empresa: Empresa,
    datos: DatosEmpresa,
    presupuesto: Presupuesto,
    seleccion: Seleccion,
    enDinero: Boolean,
): Circulo {
    val (categoria, producto) = seleccion
    val reparto = Reparto(empresa, datos, presupuesto, enDinero)
    val titulo = titulo(seleccion.nombre(datos), enDinero)
    val total = reparto.total ?: return Circulo(titulo, aviso = presupuesto.mensaje?.let { Texto.DeLaApi(it) })
    if (total.signum() == 0) return Circulo(titulo, aviso = Texto.Propio(R.string.graficos_nada_que_repartir))

    // La categoría elegida sale aparte, aunque le toque ir en "Otras", y con sus productos debajo.
    val (aparte, juntas) = reparto.categorias.partition { it.posicion < PRIMERA_DE_OTRAS || it.categoriaId == categoria }
    val filas = (aparte + reparto.otras(juntas))
        .flatMap { if (it.categoriaId == categoria) listOf(it) + reparto.productosDe(categoria) else listOf(it) }
        .map { fila ->
            when {
                categoria == null -> fila
                fila.categoriaId == categoria && fila.productoId == producto -> fila.copy(estado = Parte.Estado.ELEGIDA)
                else -> fila.copy(estado = Parte.Estado.EN_GRIS)
            }
        }

    // Una categoría es una sola parte. Se separa en sus productos si hay uno elegido. Un 0 no se puede dibujar.
    val partes = filas.filter { fila ->
        val separada = producto != null && fila.categoriaId == categoria
        fila.valor.signum() > 0 && separada == (fila.productoId != null)
    }

    val elegida = filas.find { it.estado == Parte.Estado.ELEGIDA }
    // Si hay un empate, maxBy se queda con la primera, igual que la API.
    val primera = reparto.categorias.maxByOrNull { it.valor }
    return Circulo(
        titulo,
        (elegida ?: primera)?.let { frase(it, reparto.medida, presupuesto.periodos.map { periodo -> periodo.etiqueta }) },
        if (elegida != null) Centro(elegida.porcentaje, elegida.nombre.orEmpty()) else reparto.enElCentro(total),
        partes,
        filas,
    )
}

/**
 * Las filas que puede llevar la lista al elegir cualquier cosa, en unidades y en dinero. Con la más ancha se decide
 * si va al lado del círculo.
 */
fun todasLasFilas(empresa: Empresa, datos: DatosEmpresa, presupuesto: Presupuesto): List<Parte> =
    listOf(false, true).map { Reparto(empresa, datos, presupuesto, enDinero = it) }.flatMap { reparto ->
        reparto.categorias +
            reparto.otras(reparto.categorias.filter { it.posicion >= PRIMERA_DE_OTRAS }) +
            datos.categorias.flatMap { reparto.productosDe(it.id) }
    }

/** Cuánto es cada categoría y cada producto de lo que está por vender, en unidades o en dinero. */
private class Reparto(
    empresa: Empresa,
    private val datos: DatosEmpresa,
    private val presupuesto: Presupuesto,
    private val enDinero: Boolean,
) {
    /** El código de la moneda o el nombre de la unidad. */
    val medida = if (enDinero) empresa.moneda else empresa.unidadMedida

    /** En `null` si falta un precio. */
    val total = suma(categoriaId = null, productoId = null)

    /** Lo que se agregó después de proyectar no está: todavía no tiene cuánto. */
    val categorias = datos.categorias.mapIndexedNotNull { posicion, categoria ->
        parte(categoria.id, null, categoria.nombre, posicion, suma(categoria.id, null))
    }

    fun productosDe(categoriaId: Long?): List<Parte> {
        val posicion = datos.categorias.indexOfFirst { it.id == categoriaId }
        return datos.categorias.getOrNull(posicion)?.productos.orEmpty().mapNotNull { producto ->
            parte(categoriaId, producto.id, producto.nombre, posicion, suma(categoriaId, producto.id))
        }
    }

    /** Una sola fila con lo de [categorias], o ninguna si está vacía. */
    fun otras(categorias: List<Parte>): List<Parte> {
        if (categorias.isEmpty()) return emptyList()
        return listOfNotNull(parte(null, null, null, PRIMERA_DE_OTRAS, categorias.sumOf { it.valor }))
    }

    fun enElCentro(total: BigDecimal) = Centro(if (enDinero) monto(total) else entero(total.toLong()), medida)

    private fun parte(categoriaId: Long?, productoId: Long?, nombre: String?, posicion: Int, valor: BigDecimal?): Parte? {
        if (valor == null) return null
        val cantidad = if (enDinero) conMoneda(valor, medida) else unidades(valor.toLong(), medida)
        return Parte(categoriaId, productoId, nombre, posicion, valor, parteDelTotal(valor, total), cantidad)
    }

    /** La suma de todos los periodos por vender. En `null` si falta el dato en alguno. */
    private fun suma(categoriaId: Long?, productoId: Long?): BigDecimal? = presupuesto.periodos.sumOf { periodo ->
        val valor = when {
            enDinero -> periodo.ventasBrutasDe(categoriaId, productoId)
            else -> periodo.unidadesDe(categoriaId, productoId)?.toBigDecimal()
        }
        valor ?: return null
    }
}

private fun titulo(elegido: String?, enDinero: Boolean): Texto = when {
    elegido != null -> Texto.Propio(R.string.graficos_cuanto_aporta, listOf(elegido))
    enDinero -> Texto.Propio(R.string.graficos_mas_dinero)
    else -> Texto.Propio(R.string.graficos_mas_unidades)
}

/**
 * "25 de cada 100 cajas, de enero a marzo." Con "Todo" empieza con el nombre de la categoría que va primero. El
 * número sale del porcentaje, para que siempre sea el mismo.
 */
private fun frase(parte: Parte, medida: String, etiquetas: List<String>): Texto {
    val unSolo = etiquetas.size == 1
    val periodos = if (unSolo) etiquetas else listOf(etiquetas.first(), etiquetas.last())
    val datos = listOf(parte.porcentaje.takeWhile { it.isDigit() }, medida) + periodos.map(::etiquetaEnFrase)
    return if (parte.estado == Parte.Estado.ELEGIDA) {
        Texto.Propio(if (unSolo) R.string.graficos_aporta_uno else R.string.graficos_aporta, datos)
    } else {
        val conNombre = listOf(parte.nombre.orEmpty()) + datos
        Texto.Propio(if (unSolo) R.string.graficos_primera_uno else R.string.graficos_primera, conNombre)
    }
}
