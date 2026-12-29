package predicont.espoch.pantallas.graficos

import androidx.annotation.StringRes
import java.math.RoundingMode
import java.util.Locale
import predicont.espoch.R
import predicont.espoch.datos.remoto.DatosEmpresa
import predicont.espoch.datos.remoto.Empresa
import predicont.espoch.datos.remoto.LineaPresupuesto
import predicont.espoch.datos.remoto.PeriodoPresupuesto
import predicont.espoch.datos.remoto.Presupuesto
import predicont.espoch.datos.remoto.Proyeccion
import predicont.espoch.pantallas.comun.Texto
import predicont.espoch.pantallas.comun.entero
import predicont.espoch.pantallas.comun.etiquetaEnFrase
import predicont.espoch.pantallas.comun.hastaDecimales
import predicont.espoch.pantallas.comun.parteDelTotal
import predicont.espoch.pantallas.comun.porcentajeCorto
import predicont.espoch.pantallas.comun.unidades
import predicont.espoch.pantallas.comun.unidadesDe

// Lo que se lee en "Ver cómo se calculó". La cuenta se escribe con los datos de la API, y las unidades que se
// muestran son siempre las suyas.

/** Un título, el número o la cuenta y, si hace falta, una explicación. */
data class Paso(val titulo: Texto, val valor: Texto, val nota: Texto? = null)

data class Cuenta(
    /** La ecuación o, con una categoría o un producto, qué parte es. No cambia de un periodo a otro. */
    val parte: Paso,
    /** La cuenta del periodo elegido, si está por vender. */
    val periodo: Paso? = null,
    /** Lo que se lee en lugar de la cuenta si el periodo ya se vendió. */
    val vendido: Texto? = null,
)

/**
 * La cuenta de lo elegido, que ya debe estar vigente. En `null` si falta con qué escribirla: la ecuación, con
 * "Todo", o el reparto, con una categoría o un producto.
 */
fun cuenta(
    empresa: Empresa,
    datos: DatosEmpresa,
    presupuesto: Presupuesto,
    proyeccion: Proyeccion?,
    seleccion: Seleccion,
): Cuenta? {
    val (categoria, producto) = seleccion
    val tendencia = tendencia(datos, presupuesto, seleccion)
    val elegido = tendencia.elegido
    val porVender = presupuesto.periodos.find { it.numero == elegido.numero }
    // La participación es igual en todos los periodos: basta con mirar el primero.
    val linea = presupuesto.periodos.first().lineas
        .find { it.categoriaId == categoria && (producto == null || it.productoId == producto) }

    val cuenta = when {
        categoria == null -> proyeccion?.let { deTodo(empresa, it, tendencia.vendidos, porVender) }
        linea == null -> null
        producto != null -> deProducto(empresa, linea, porVender)
        linea.productoId != null -> deCategoriaConProductos(empresa, presupuesto, linea, porVender)
        else -> deCategoria(empresa, linea, porVender)
    }
    val yaSeVendio = porVender == null && elegido.unidades != null
    return if (yaSeVendio) cuenta?.copy(vendido = vendido(empresa, elegido.etiqueta)) else cuenta
}

private fun deTodo(empresa: Empresa, proyeccion: Proyeccion, vendidos: List<Punto>, porVender: PeriodoPresupuesto?) =
    Cuenta(
        Paso(
            Texto.Propio(R.string.graficos_cuenta_ecuacion),
            Texto.DeLaApi(proyeccion.ecuacion),
            queEsX(empresa, vendidos),
        ),
        porVender?.let { recta(empresa, proyeccion, it) },
    )

/** "X es el número del mes: enero es 1 y marzo es 3." Con menos de dos vendidos no hay con qué explicarlo. */
private fun queEsX(empresa: Empresa, vendidos: List<Punto>): Texto? {
    if (vendidos.size < 2) return null
    val ejemplos = listOf(vendidos.first(), vendidos.last())
        .flatMap { listOf(etiquetaEnFrase(it.etiqueta), entero(it.numero.toLong())) }
    return Texto.Propio(textosDe(empresa.tipoPeriodo).queEsX, ejemplos)
}

/** "En marzo, X es 3", "20 + 4,5 × 3 = 33,5" y "Se redondea a 34 cajas.". */
private fun recta(empresa: Empresa, proyeccion: Proyeccion, periodo: PeriodoPresupuesto): Paso {
    val baja = proyeccion.b.signum() < 0
    val x = entero(periodo.numero.toLong())
    val resultado = hastaDecimales(proyeccion.a + proyeccion.b * periodo.numero.toBigDecimal(), 2)
    val sinRedondear = resultado == entero(periodo.total.unidades)
    return Paso(
        Texto.Propio(R.string.graficos_cuenta_x, listOf(etiquetaEnFrase(periodo.etiqueta), x)),
        Texto.Propio(
            if (baja) R.string.graficos_cuenta_recta_baja else R.string.graficos_cuenta_recta,
            listOf(hastaDecimales(proyeccion.a, 4), hastaDecimales(proyeccion.b.abs(), 4), x, resultado),
        ),
        Texto.Propio(
            if (sinRedondear) R.string.graficos_cuenta_son else R.string.graficos_cuenta_se_redondea,
            listOf(unidades(periodo.total.unidades, empresa.unidadMedida)),
        ),
    )
}

/** Una categoría sin productos: su participación y la cuenta sobre el total del periodo. */
private fun deCategoria(empresa: Empresa, linea: LineaPresupuesto, porVender: PeriodoPresupuesto?) = Cuenta(
    Paso(Texto.Propio(R.string.graficos_cuenta_parte_total, listOf(linea.categoria)), escrito(participacion(linea))),
    porVender?.let { reparto(empresa, linea, it, it.total.unidades, DEL_TOTAL) },
)

/** La API no entrega la participación de una categoría con productos: va el porcentaje del círculo, en unidades. */
private fun deCategoriaConProductos(
    empresa: Empresa,
    presupuesto: Presupuesto,
    linea: LineaPresupuesto,
    porVender: PeriodoPresupuesto?,
): Cuenta {
    val suyas = presupuesto.periodos.sumOf { it.unidadesDe(linea.categoriaId, null) ?: 0 }
    val todas = presupuesto.periodos.sumOf { it.total.unidades }
    return Cuenta(
        Paso(
            Texto.Propio(R.string.graficos_cuenta_parte_total, listOf(linea.categoria)),
            escrito(parteDelTotal(suyas, todas)),
        ),
        porVender?.let { periodo ->
            val deEste = entero(periodo.unidadesDe(linea.categoriaId, null) ?: 0)
            val total = unidades(periodo.total.unidades, empresa.unidadMedida)
            Paso(en(periodo), Texto.Propio(R.string.graficos_cuenta_de, listOf(deEste, total)), DEL_TOTAL)
        },
    )
}

/** Un producto: su participación dentro de la categoría y la cuenta sobre las unidades de ella. */
private fun deProducto(empresa: Empresa, linea: LineaPresupuesto, porVender: PeriodoPresupuesto?): Cuenta {
    val nombres = listOf(linea.producto.orEmpty(), linea.categoria)
    val nota = Texto.Propio(R.string.graficos_cuenta_de_la_categoria, listOf(linea.categoria))
    return Cuenta(
        Paso(Texto.Propio(R.string.graficos_cuenta_parte_categoria, nombres), escrito(participacion(linea))),
        porVender?.let { reparto(empresa, linea, it, it.unidadesDe(linea.categoriaId, null) ?: 0, nota) },
    )
}

/**
 * "25 % de 80 = 20 cajas", de las unidades [base]. La última línea del reparto recibe el remanente: si por eso la
 * cuenta no da las unidades de la API, se ve lo que da y se explica en lugar de [nota].
 */
private fun reparto(
    empresa: Empresa,
    linea: LineaPresupuesto,
    periodo: PeriodoPresupuesto,
    base: Long,
    nota: Texto,
): Paso {
    val deLaApi = periodo.unidadesDe(linea.categoriaId, linea.productoId) ?: 0
    val unidades = unidades(deLaApi, empresa.unidadMedida)
    val cuenta = linea.participacion * base.toBigDecimal()
    val coincide = cuenta.setScale(0, RoundingMode.HALF_UP).toLong() == deLaApi
    return Paso(
        en(periodo),
        Texto.Propio(
            R.string.graficos_cuenta_porcentaje,
            listOf(participacion(linea), entero(base), if (coincide) unidades else hastaDecimales(cuenta, 2)),
        ),
        if (coincide) nota else Texto.Propio(R.string.graficos_cuenta_remanente, listOf(unidades)),
    )
}

/** De 0,25 a "25 %". */
private fun participacion(linea: LineaPresupuesto): String = porcentajeCorto(linea.participacion.movePointRight(2))

private fun en(periodo: PeriodoPresupuesto) =
    Texto.Propio(R.string.graficos_cuenta_en, listOf(etiquetaEnFrase(periodo.etiqueta)))

private val DEL_TOTAL = Texto.Propio(R.string.graficos_cuenta_del_total)

/** Un número de la API que ya tiene su forma: no necesita un texto de la app. */
private fun escrito(numero: String) = Texto.DeLaApi(numero)

private fun vendido(empresa: Empresa, etiqueta: String): Texto {
    // Va al inicio de la frase, y la empresa pudo escribirlo en minúscula.
    val periodo = etiqueta.replaceFirstChar { it.titlecase(Locale.ROOT) }
    return Texto.Propio(textosDe(empresa.tipoPeriodo).yaVendido, listOf(periodo))
}

/** Los dos textos que nombran el tipo de periodo de la empresa. */
private class TextosDelTipo(@param:StringRes val queEsX: Int, @param:StringRes val yaVendido: Int)

private fun textosDe(tipoPeriodo: String) = when (tipoPeriodo) {
    "SEMANAL" -> TextosDelTipo(R.string.graficos_cuenta_x_semana, R.string.graficos_cuenta_vendido_semana)
    "MENSUAL" -> TextosDelTipo(R.string.graficos_cuenta_x_mes, R.string.graficos_cuenta_vendido_mes)
    "TRIMESTRAL" -> TextosDelTipo(R.string.graficos_cuenta_x_trimestre, R.string.graficos_cuenta_vendido_trimestre)
    "ANUAL" -> TextosDelTipo(R.string.graficos_cuenta_x_anio, R.string.graficos_cuenta_vendido_anio)
    else -> TextosDelTipo(R.string.graficos_cuenta_x_periodo, R.string.graficos_cuenta_vendido_periodo)
}
