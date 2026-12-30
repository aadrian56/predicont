package predicont.espoch.pantallas.comun

import android.text.SpannableString
import android.text.Spanned
import android.text.style.RelativeSizeSpan
import androidx.annotation.StringRes
import java.math.BigDecimal
import java.math.RoundingMode
import java.text.DecimalFormat
import java.text.DecimalFormatSymbols
import java.util.Locale
import predicont.espoch.R

// Cómo se escriben los datos en toda la app, igual que en la web. Las reglas están en HU-21, sección 5.

/** Lo que se ve si la API no entrega un dato: nunca un 0. */
const val SIN_DATO = "—"

/** Separa los miles y el signo de %. Es un espacio que no deja partir el número entre dos líneas. */
private const val ESPACIO = '\u00A0'

private val CIEN = BigDecimal(100)

/** "12 345,60" */
fun monto(valor: BigDecimal?): String = valor?.let { escribir(it, "#,##0.00") } ?: SIN_DATO

/** "12 345,60 USD" */
fun conMoneda(valor: BigDecimal?, moneda: String): String = if (valor == null) SIN_DATO else "${monto(valor)} $moneda"

/**
 * Un monto ya escrito, "12 345,60 USD", con la moneda en letra más chica. [parte]: cuánto mide en relación
 * con el número. La moneda empieza en el primer espacio común, porque el de los miles es otro.
 */
fun conMonedaChica(escrito: String, parte: Float): CharSequence = SpannableString(escrito).apply {
    val moneda = escrito.indexOf(' ')
    if (moneda >= 0) setSpan(RelativeSizeSpan(parte), moneda, length, Spanned.SPAN_INCLUSIVE_EXCLUSIVE)
}

/** "2 500" */
fun entero(valor: Long): String = escribir(valor.toBigDecimal(), "#,##0")

/** "2 500 cajas", con la unidad tal como la escribió la empresa. */
fun unidades(cantidad: Long?, unidad: String): String = if (cantidad == null) SIN_DATO else "${entero(cantidad)} $unidad"

/** "8,25 %": para los porcentajes que entrega la API. */
fun porcentaje(valor: BigDecimal?): String = if (valor == null) SIN_DATO else "${monto(valor)}$ESPACIO%"

/** "70 %", o "62,50 %" si no es entero: para el contado y el crédito. */
fun porcentajeCorto(valor: BigDecimal?): String {
    val esEntero = valor != null && valor.stripTrailingZeros().scale() <= 0
    return if (esEntero) "${escribir(valor, "#,##0")}$ESPACIO%" else porcentaje(valor)
}

/** Qué parte del total es, redondeada a entero: "12 %". */
fun parteDelTotal(parte: BigDecimal?, total: BigDecimal?): String {
    if (parte == null || total == null || total.signum() == 0) return SIN_DATO
    return "${escribir(parte.multiply(CIEN).divide(total, 0, RoundingMode.HALF_UP), "#,##0")}$ESPACIO%"
}

fun parteDelTotal(parte: Long, total: Long): String = parteDelTotal(parte.toBigDecimal(), total.toBigDecimal())

/**
 * "1 234,5": con [maximo] decimales como mucho y sin los ceros que sobran, para escribir una cuenta. El
 * signo menos es el de la ecuación de la API.
 */
fun hastaDecimales(valor: BigDecimal, maximo: Int): String {
    val redondeado = valor.setScale(maximo, RoundingMode.HALF_UP)
    val numero = escribir(redondeado.abs(), "#,##0.${"#".repeat(maximo)}")
    return if (redondeado.signum() < 0) "−$numero" else numero
}

/**
 * "0,3064" o "1234,5000": siempre con cuatro decimales y sin separar los miles, igual que la ecuación de la API,
 * que se lee al lado.
 */
fun conCuatroDecimales(valor: BigDecimal?): String {
    if (valor == null) return SIN_DATO
    val redondeado = valor.setScale(4, RoundingMode.HALF_UP)
    val numero = escribir(redondeado.abs(), "0.0000")
    return if (redondeado.signum() < 0) "−$numero" else numero
}

/** Si sobran decimales, la mitad sube, como en la web y en Excel. Por su cuenta, DecimalFormat la lleva al par. */
private fun escribir(valor: BigDecimal, forma: String): String {
    val signos = DecimalFormatSymbols(Locale.ROOT).apply {
        groupingSeparator = ESPACIO
        decimalSeparator = ','
    }
    return DecimalFormat(forma, signos).apply { roundingMode = RoundingMode.HALF_UP }.format(valor)
}

private val MESES = listOf(
    "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
)

/** Un mes, completo o de tres letras, solo o con su año: las formas que continúa la API. */
private val MES = Regex(
    "(${(MESES + MESES.map { it.take(3) }).joinToString("|")})( [0-9]{4})?",
    RegexOption.IGNORE_CASE,
)

private val TEXTO_Y_NUMERO = Regex("[^0-9]+([0-9]+)")

/** Más corto que esto, un nombre ya entra debajo de una barra: "T10" o "2027". */
private const val LARGO_CORTO = 4

/** El nombre de un periodo debajo de una barra: "Jun" en lugar de "Junio" y "6" en lugar de "Periodo 6". */
fun etiquetaCorta(etiqueta: String): String = when {
    MES.matches(etiqueta) -> etiqueta.take(3)
    etiqueta.length > LARGO_CORTO -> TEXTO_Y_NUMERO.matchEntire(etiqueta)?.groupValues?.get(1) ?: etiqueta
    else -> etiqueta
}

/** El nombre de un periodo dentro de una frase: "junio". Solo los meses cambian. */
fun etiquetaEnFrase(etiqueta: String): String =
    if (MES.matches(etiqueta)) etiqueta.lowercase(Locale.ROOT) else etiqueta

/** "De enero a marzo se espera vender" o, con un solo periodo, "En julio se espera vender". */
fun seEsperaVender(etiquetas: List<String>): Texto? {
    val nombres = etiquetas.map(::etiquetaEnFrase)
    return when (nombres.size) {
        0 -> null
        1 -> Texto.Propio(R.string.se_espera_vender_uno, nombres)
        else -> Texto.Propio(R.string.se_espera_vender_varios, listOf(nombres.first(), nombres.last()))
    }
}

/** "Mensual", según el tipo de periodo que entrega la API. */
@StringRes
fun nombreTipoPeriodo(tipo: String): Int = when (tipo) {
    "SEMANAL" -> R.string.periodo_semanal
    "MENSUAL" -> R.string.periodo_mensual
    "TRIMESTRAL" -> R.string.periodo_trimestral
    "ANUAL" -> R.string.periodo_anual
    else -> R.string.pestana_periodo
}

/** "Por mes": el nombre de la tercera pestaña. */
@StringRes
fun nombrePestana(tipo: String): Int = when (tipo) {
    "SEMANAL" -> R.string.pestana_semana
    "MENSUAL" -> R.string.pestana_mes
    "TRIMESTRAL" -> R.string.pestana_trimestre
    "ANUAL" -> R.string.pestana_anio
    else -> R.string.pestana_periodo
}
