package predicont.espoch.pantallas.confiabilidad

import androidx.annotation.StringRes
import java.math.BigDecimal
import java.math.RoundingMode
import kotlin.math.abs
import kotlin.math.sign
import predicont.espoch.R
import predicont.espoch.datos.remoto.PeriodoTendencia
import predicont.espoch.datos.remoto.Proyeccion
import predicont.espoch.pantallas.comun.SIN_DATO
import predicont.espoch.pantallas.comun.Texto
import predicont.espoch.pantallas.comun.conCuatroDecimales
import predicont.espoch.pantallas.comun.entero
import predicont.espoch.pantallas.comun.hastaDecimales
import predicont.espoch.pantallas.comun.monto
import predicont.espoch.pantallas.comun.porcentaje
import predicont.espoch.pantallas.comun.porcentajeCorto
import predicont.espoch.pantallas.comun.unidades

// Lo que se lee y lo que se dibuja en "Confiabilidad". El nivel, el R² y la tendencia son siempre los de la API.

/** El dibujo que acompaña a cada razón. */
enum class Signo { VISTO, NEUTRO, AVISO }

/**
 * Los niveles que entrega la API, con el R² donde empieza su zona. Es el único lugar de la app con los límites: sirven
 * para dibujar el medidor y para escribir el porcentaje, no para decidir el nivel.
 */
enum class Nivel(
    val desde: BigDecimal,
    val signo: Signo,
    val nombre: Texto,
    val consejo: Texto,
    val porQue: Texto,
    val razon: Texto,
    @param:StringRes val sigue: Int,
) {
    ALTA(
        BigDecimal("0.90"),
        Signo.VISTO,
        Texto.Propio(R.string.confiabilidad_alta),
        Texto.Propio(R.string.confiabilidad_consejo_alta),
        Texto.Propio(R.string.confiabilidad_por_que_alta),
        Texto.Propio(R.string.confiabilidad_razon_alta),
        R.string.confiabilidad_sigue_alta,
    ),
    MEDIA(
        BigDecimal("0.70"),
        Signo.NEUTRO,
        Texto.Propio(R.string.confiabilidad_media),
        Texto.Propio(R.string.confiabilidad_consejo_media),
        Texto.Propio(R.string.confiabilidad_por_que_media),
        Texto.Propio(R.string.confiabilidad_razon_media),
        R.string.confiabilidad_sigue_media,
    ),
    BAJA(
        BigDecimal.ZERO,
        Signo.AVISO,
        Texto.Propio(R.string.confiabilidad_baja),
        Texto.Propio(R.string.confiabilidad_consejo_baja),
        Texto.Propio(R.string.confiabilidad_por_que_baja),
        Texto.Propio(R.string.confiabilidad_razon_baja),
        R.string.confiabilidad_sigue_baja,
    ),
}

data class Razon(val signo: Signo, val titulo: Texto, val detalle: Texto)

/** Lo que se lee en la pestaña, sin las barras. */
data class Confiabilidad(
    /** En `null` si no hay R²: entonces no hay aguja, ni razones, y se lee el [aviso]. */
    val nivel: Nivel?,
    /** El del medidor. En `null` si no aplica, porque en su lugar va el motivo. */
    val porcentaje: String?,
    /** "¿Por qué es alta?" */
    val porQue: Texto? = null,
    val razones: List<Razon> = emptyList(),
    val aviso: Texto? = null,
)

/** Todo lo que se lee de la confiabilidad. Un nivel que esta versión no conozca se trata como si faltara. */
fun confiabilidad(tipoPeriodo: String, proyeccion: Proyeccion): Confiabilidad {
    if (proyeccion.confiabilidad == NO_APLICA) {
        return Confiabilidad(nivel = null, porcentaje = null, aviso = Texto.Propio(R.string.confiabilidad_no_aplica))
    }
    val nivel = Nivel.entries.find { it.name == proyeccion.confiabilidad }
    val r2 = proyeccion.r2
    if (nivel == null || r2 == null) {
        return Confiabilidad(nivel = null, SIN_DATO, aviso = Texto.Propio(R.string.confiabilidad_sin_calcular))
    }

    val porcentaje = porcentajeR2(r2, nivel)
    val textos = textosDe(tipoPeriodo)
    return Confiabilidad(
        nivel,
        porcentaje,
        nivel.porQue,
        listOf(
            Razon(nivel.signo, nivel.razon, Texto.Propio(nivel.sigue, listOf(porcentaje) + limites(nivel))),
            Razon(
                nivel.signo,
                Texto.Propio(textos.seCalculoCon, listOf(entero(proyeccion.n.toLong()))),
                Texto.Propio(textos.masFirme),
            ),
        ),
    )
}

/**
 * "96 %". Si al redondear se lee en la zona de otro nivel, lleva 2 decimales ("89,96 %") y, si todavía no alcanza, los
 * que hagan falta hasta 4, que son los que trae el R² de la API.
 */
fun porcentajeR2(r2: BigDecimal, nivel: Nivel): String {
    val valor = r2.movePointRight(2)
    val decimales = listOf(0, 2, 3, 4).find { zona(valor.setScale(it, RoundingMode.HALF_UP)) == nivel }
    return when (decimales) {
        0 -> porcentajeCorto(valor.setScale(0, RoundingMode.HALF_UP))
        2 -> porcentaje(valor)
        else -> "${hastaDecimales(valor, 4)}\u00A0%"
    }
}

/** En qué zona del medidor se lee un porcentaje. */
private fun zona(porcentaje: BigDecimal): Nivel =
    Nivel.entries.first { porcentaje >= it.desde.movePointRight(2) || it == Nivel.BAJA }

/** El periodo en que lo vendido más se alejó de la tendencia, hacia arriba o hacia abajo. Si hay empate, el primero. */
fun masAlejado(tendencia: List<PeriodoTendencia>): PeriodoTendencia? =
    tendencia.maxByOrNull { abs(it.unidades - it.tendencia) }

/** Lo que se lee del periodo elegido en las barras. */
data class Comparacion(
    /** "Marzo: 10 cajas" */
    val vendido: Texto,
    val tendencia: Texto,
    /** "2 más", "2 menos" o "Igual" */
    val diferencia: Texto,
    /** Si vendió más de lo que marcaba la tendencia, o menos. En `null` si vendió igual. */
    val sube: Boolean?,
)

/** La diferencia es la resta de los dos enteros de la API, para que cuadre con lo que se lee. */
fun comparacion(periodo: PeriodoTendencia, unidad: String): Comparacion {
    val diferencia = periodo.unidades - periodo.tendencia
    val cantidad = listOf(entero(abs(diferencia)))
    return Comparacion(
        Texto.Propio(R.string.confiabilidad_vendido, listOf(periodo.etiqueta, unidades(periodo.unidades, unidad))),
        // Puede ser negativa, y su signo menos es el mismo de la ecuación.
        Texto.Propio(R.string.confiabilidad_marcaba, listOf(hastaDecimales(periodo.tendencia.toBigDecimal(), 1))),
        when (diferencia.sign) {
            1 -> Texto.Propio(R.string.confiabilidad_mas, cantidad)
            -1 -> Texto.Propio(R.string.confiabilidad_menos, cantidad)
            else -> Texto.Propio(R.string.confiabilidad_igual)
        },
        sube = if (diferencia == 0L) null else diferencia > 0,
    )
}

/** De [menor], abajo del dibujo, a [mayor], arriba. El 0 siempre entra, porque de ahí nacen las barras. */
data class Escala(val menor: Long, val mayor: Long) {

    /** A qué altura va un valor: 0 es abajo y 1, arriba. */
    fun altura(valor: Long): Float =
        if (mayor == menor) 0f else ((valor - menor).toDouble() / (mayor - menor)).toFloat()
}

/** La que hace entrar completas a las barras y a la línea, también si la tendencia empieza debajo de 0. */
fun escala(tendencia: List<PeriodoTendencia>): Escala {
    val valores = tendencia.flatMap { listOf(it.unidades, it.tendencia) } + 0L
    return Escala(valores.min(), valores.max())
}

/** Un dato de la cuenta con su símbolo: "ΣX" y "15". */
data class Suma(val nombre: Texto, val valor: String)

/** Lo que se lee en "Ver cómo se calculó". */
data class Calculo(
    /** "Coeficiente R² (es Alta desde 0,90 y Media desde 0,70)", con los límites de [Nivel]. */
    val queEsR2: Texto,
    val r2: Texto,
    val ecuacion: String,
    val sumas: List<Suma>,
    val b: Texto,
    val a: Texto,
)

fun calculo(proyeccion: Proyeccion): Calculo = with(proyeccion) {
    fun suma(@StringRes nombre: Int, valor: BigDecimal) = Suma(Texto.Propio(nombre), hastaDecimales(valor, 4))
    Calculo(
        Texto.Propio(R.string.calculo_que_es_r2, listOf(Nivel.ALTA, Nivel.MEDIA).map { monto(it.desde) }),
        when {
            confiabilidad == NO_APLICA -> Texto.Propio(R.string.calculo_r2_no_aplica)
            r2 == null -> Texto.DeLaApi(SIN_DATO)
            else -> Texto.Propio(R.string.calculo_r2, listOf(conCuatroDecimales(r2)))
        },
        ecuacion,
        listOf(
            suma(R.string.calculo_n, n.toBigDecimal()),
            suma(R.string.calculo_suma_x, sumaX),
            suma(R.string.calculo_suma_y, sumaY),
            suma(R.string.calculo_suma_x2, sumaX2),
            suma(R.string.calculo_suma_xy, sumaXY),
        ),
        b = Texto.Propio(R.string.calculo_b, listOf(conCuatroDecimales(b))),
        a = Texto.Propio(R.string.calculo_a, listOf(conCuatroDecimales(a))),
    )
}

/** Una fila de "¿Qué significa cada nivel?": "Alta: desde 90 %" y su explicación. */
data class Significado(val nivel: Nivel, val titulo: Texto, val detalle: Texto)

/** Los tres niveles, de Alta a Baja. */
fun queSignifica(tipoPeriodo: String): List<Significado> = listOf(
    Significado(
        Nivel.ALTA,
        Texto.Propio(R.string.confiabilidad_desde_alta, limites(Nivel.ALTA)),
        Texto.Propio(R.string.confiabilidad_significa_alta),
    ),
    Significado(
        Nivel.MEDIA,
        Texto.Propio(R.string.confiabilidad_desde_media, limites(Nivel.MEDIA)),
        Texto.Propio(R.string.confiabilidad_significa_media),
    ),
    Significado(
        Nivel.BAJA,
        Texto.Propio(R.string.confiabilidad_desde_baja, limites(Nivel.BAJA)),
        Texto.Propio(textosDe(tipoPeriodo).cambian),
    ),
)

/** Los límites de un nivel como se leen: "90 %" en Alta, "70" y "90 %" en Media, y "70 %" en Baja. */
private fun limites(nivel: Nivel): List<String> {
    val alta = Nivel.ALTA.desde.movePointRight(2).setScale(0)
    val media = Nivel.MEDIA.desde.movePointRight(2).setScale(0)
    return when (nivel) {
        Nivel.ALTA -> listOf(porcentajeCorto(alta))
        Nivel.MEDIA -> listOf(entero(media.toLong()), porcentajeCorto(alta))
        Nivel.BAJA -> listOf(porcentajeCorto(media))
    }
}

/** Lo que entrega la API si todas las ventas son iguales. */
private const val NO_APLICA = "NO_APLICA"

/** Los textos que nombran el tipo de periodo de la empresa. Van completos, porque cambia el género. */
private class TextosDelTipo(
    @param:StringRes val seCalculoCon: Int,
    @param:StringRes val masFirme: Int,
    @param:StringRes val cambian: Int,
)

private fun textosDe(tipoPeriodo: String) = when (tipoPeriodo) {
    "SEMANAL" -> TextosDelTipo(
        R.string.confiabilidad_con_semana, R.string.confiabilidad_firme_semana, R.string.confiabilidad_cambian_semana,
    )
    "MENSUAL" -> TextosDelTipo(
        R.string.confiabilidad_con_mes, R.string.confiabilidad_firme_mes, R.string.confiabilidad_cambian_mes,
    )
    "TRIMESTRAL" -> TextosDelTipo(
        R.string.confiabilidad_con_trimestre,
        R.string.confiabilidad_firme_trimestre,
        R.string.confiabilidad_cambian_trimestre,
    )
    "ANUAL" -> TextosDelTipo(
        R.string.confiabilidad_con_anio, R.string.confiabilidad_firme_anio, R.string.confiabilidad_cambian_anio,
    )
    else -> TextosDelTipo(
        R.string.confiabilidad_con_periodo, R.string.confiabilidad_firme_periodo, R.string.confiabilidad_cambian_periodo,
    )
}
