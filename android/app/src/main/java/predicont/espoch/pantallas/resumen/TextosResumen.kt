package predicont.espoch.pantallas.resumen

import androidx.annotation.StringRes
import java.math.BigDecimal
import predicont.espoch.R
import predicont.espoch.datos.remoto.Empresa
import predicont.espoch.datos.remoto.PeriodoResumen
import predicont.espoch.datos.remoto.Presupuesto
import predicont.espoch.datos.remoto.Resumen
import predicont.espoch.pantallas.comun.SIN_DATO
import predicont.espoch.pantallas.comun.Texto
import predicont.espoch.pantallas.comun.TextoConFlecha
import predicont.espoch.pantallas.comun.conMoneda
import predicont.espoch.pantallas.comun.entero
import predicont.espoch.pantallas.comun.etiquetaCorta
import predicont.espoch.pantallas.comun.etiquetaEnFrase
import predicont.espoch.pantallas.comun.monto
import predicont.espoch.pantallas.comun.porcentaje
import predicont.espoch.pantallas.comun.porcentajeCorto
import predicont.espoch.pantallas.comun.seEsperaVender
import predicont.espoch.pantallas.comun.unidades

/**
 * Todo lo que se lee en la pestaña "Resumen", ya escrito y de arriba hacia abajo. No usa vistas: por eso
 * se puede probar con los valores exactos de los casos del PLAN.
 */
class TextosResumen(empresa: Empresa, resumen: Resumen, presupuesto: Presupuesto?, cargando: Boolean) {

    private val moneda = empresa.moneda
    private val totales = resumen.totales
    private val indicadores = resumen.indicadores

    // Los avisos, en el mismo orden que la web.
    val pendiente: Texto? = if (resumen.pendienteRecalculo) Texto.Propio(R.string.resumen_pendiente) else null
    val falta: Texto? = resumen.mensaje?.let { Texto.DeLaApi(it) }

    // El panel oscuro.
    val frase: Texto? = seEsperaVender(resumen.periodos.map { it.etiqueta })
    val total: String = conMoneda(totales.ventasNetas, moneda)
    val crecimiento: TextoConFlecha? = cuantoCrece(resumen)

    // Las barras: una por periodo.
    @StringRes
    val pregunta: Int = preguntaDe(empresa.tipoPeriodo)
    val explicacion: Texto = Texto.Propio(R.string.resumen_ventas_netas, listOf(moneda))
    val barras: List<TextosBarra> = resumen.periodos.map {
        TextosBarra(it.ventasNetas, monto(it.ventasNetas), debajoDe(it, empresa.unidadMedida))
    }

    /** Lo mismo para el lector de pantalla, porque las barras son un dibujo. */
    val descripcionBarras: String = resumen.periodos.joinToString(" ") {
        val monto = if (it.ventasNetas == null) "" else "${conMoneda(it.ventasNetas, moneda)}, "
        "${it.etiqueta}: $monto${unidades(it.unidades, empresa.unidadMedida)}."
    }

    // El cobro. El porcentaje de contado está en el presupuesto y no en el resumen: mientras puede
    // llegar, su lugar queda en blanco, porque una raya diría que falta.
    private val porLlegar = presupuesto == null && cargando
    private val parteContado = presupuesto?.porcentajeContado
    val contado: Cobro = cobro(parteContado, totales.contado)
    val credito: Cobro = cobro(parteContado?.let { CIEN - it }, totales.credito)

    private fun cobro(parte: BigDecimal?, monto: BigDecimal?) =
        Cobro(parte, if (porLlegar) "" else porcentajeCorto(parte), conMoneda(monto, moneda))

    // Los cuatro datos del final.
    val categoriaLider: String = indicadores.categoriaLider ?: SIN_DATO
    val precioPromedio: String = conMoneda(indicadores.precioPromedio, moneda)
    val ventasBrutas: String = conMoneda(totales.ventasBrutas, moneda)
    val nombreDescuentos: Texto =
        Texto.Propio(R.string.resumen_descuentos, listOf(porcentaje(indicadores.porcentajeDescuento)))
    val descuentos: String = conMoneda(totales.descuento, moneda)
}

/** Una barra: su [valor], el monto que va [arriba] y las formas del texto de [abajo]. */
class TextosBarra(val valor: BigDecimal?, val arriba: String, val abajo: List<DebajoDeBarra>)

/** El periodo y, en la línea siguiente, sus unidades. */
class DebajoDeBarra(val periodo: String, val unidades: String)

/** Lo que se cobrará de contado o a crédito. [parte] es su porcentaje, y también lo que mide en la barra. */
class Cobro(val parte: BigDecimal?, val porcentaje: String, val monto: String)

private val CIEN = BigDecimal(100)

/** Del primer al último periodo: "En marzo, 4,30 % más que en enero". Con uno solo no hay qué comparar. */
private fun cuantoCrece(resumen: Resumen): TextoConFlecha? {
    if (resumen.periodos.size < 2) return null
    val primero = etiquetaEnFrase(resumen.periodos.first().etiqueta)
    val ultimo = etiquetaEnFrase(resumen.periodos.last().etiqueta)
    val crecimiento = resumen.indicadores.crecimientoVentasNetas
    val cuanto = porcentaje(crecimiento?.abs())
    return when (crecimiento?.signum()) {
        null -> TextoConFlecha(Texto.Propio(R.string.resumen_crecimiento, listOf(cuanto)))
        1 -> TextoConFlecha(Texto.Propio(R.string.resumen_sube, listOf(ultimo, cuanto, primero)), sube = true)
        -1 -> TextoConFlecha(Texto.Propio(R.string.resumen_baja, listOf(ultimo, cuanto, primero)), sube = false)
        else -> TextoConFlecha(Texto.Propio(R.string.resumen_igual, listOf(ultimo, primero)))
    }
}

/** "¿Cuánto se venderá cada mes?", según el tipo de periodo que entrega la API. */
@StringRes
private fun preguntaDe(tipo: String): Int = when (tipo) {
    "SEMANAL" -> R.string.resumen_cada_semana
    "MENSUAL" -> R.string.resumen_cada_mes
    "TRIMESTRAL" -> R.string.resumen_cada_trimestre
    "ANUAL" -> R.string.resumen_cada_anio
    else -> R.string.resumen_cada_periodo
}

/**
 * El texto de abajo, de la forma más completa a la más angosta: el periodo entero o abreviado, con las
 * unidades en una línea o en dos. BarrasView usa la primera que entra.
 */
private fun debajoDe(periodo: PeriodoResumen, unidad: String): List<DebajoDeBarra> {
    val corta = etiquetaCorta(periodo.etiqueta)
    val enUnaLinea = unidades(periodo.unidades, unidad)
    val enDosLineas = "${entero(periodo.unidades)}\n$unidad"
    return listOf(
        DebajoDeBarra(periodo.etiqueta, enUnaLinea),
        DebajoDeBarra(corta, enUnaLinea),
        DebajoDeBarra(periodo.etiqueta, enDosLineas),
        DebajoDeBarra(corta, enDosLineas),
    )
}
