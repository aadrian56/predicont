package predicont.espoch.pantallas.comun

import android.content.Context
import android.graphics.Canvas
import android.graphics.Paint
import android.graphics.Path
import android.text.Layout
import android.text.StaticLayout
import android.text.TextPaint
import android.util.AttributeSet
import android.view.View
import androidx.core.content.res.ResourcesCompat
import androidx.core.content.withStyledAttributes
import androidx.core.graphics.withTranslation
import java.math.BigDecimal
import java.math.MathContext
import kotlin.math.ceil
import kotlin.math.max
import kotlin.math.min
import predicont.espoch.R

/**
 * Una barra de [BarrasView]. Sin [valor] no se dibuja, pero sus textos sí. En [abajo] van las formas de un
 * mismo texto, de la más completa a la más angosta. Todas las barras tienen la misma cantidad.
 */
class Barra(val valor: BigDecimal?, val abajo: List<CharSequence>, val arriba: CharSequence = "")

/**
 * Qué parte de la más alta es cada barra, de 0 a 1. Todas empiezan en 0: si una se ve el doble de alta
 * que otra, es porque vale el doble.
 */
fun alturas(valores: List<BigDecimal?>): List<Float> {
    val mayor = valores.filterNotNull().maxOrNull() ?: BigDecimal.ZERO
    return valores.map { valor ->
        if (valor == null || mayor.signum() == 0) 0f else valor.divide(mayor, MathContext.DECIMAL32).toFloat()
    }
}

/** Cuál de las formas usar, según lo que ocupa cada una: la primera que entra o, si ninguna, la más angosta. */
fun elegirForma(anchos: List<Int>, disponible: Int): Int {
    val laQueEntra = anchos.indexOfFirst { it <= disponible }
    return if (laQueEntra >= 0) laQueEntra else anchos.indices.minByOrNull { anchos[it] } ?: 0
}

/**
 * Una barra por periodo, con sus textos arriba y abajo. Se reparten el ancho y, si falta, se angostan
 * hasta que entran todas. Si no entran todos los textos, se ven solo el primero y el último; dentro de
 * un HorizontalScrollView se ven todos, porque ahí las barras se pueden deslizar.
 */
class BarrasView(contexto: Context, atributos: AttributeSet?) : View(contexto, atributos) {

    private class Columna(val altura: Float, val arriba: StaticLayout?, val formas: List<StaticLayout?>)

    private var columnas = emptyList<Columna>()

    /** Cuál de las formas del texto de abajo se ve. Es la misma en todas las barras. */
    private var elegida = 0
    private val Columna.abajo get() = formas[elegida]

    private val dp = resources.displayMetrics.density
    private val separacion = 6 * dp
    private val espacioTexto = 4 * dp

    private var barraAncho = 0f
    private var barraAlto = 0f
    private var barraLinea = 0f
    private val esquinas = FloatArray(8)

    private val letra = TextPaint(Paint.ANTI_ALIAS_FLAG).apply {
        typeface = ResourcesCompat.getFont(contexto, R.font.bricolage_grotesque)
        color = contexto.getColor(R.color.texto_ayuda)
    }
    private val relleno = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = contexto.getColor(R.color.amarillo) }

    /** Sin él, el amarillo casi no se distingue del blanco. */
    private val borde = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        style = Paint.Style.STROKE
        strokeWidth = dp
        color = contexto.getColor(R.color.borde_barra)
    }
    private val linea = Paint().apply { color = contexto.getColor(R.color.grafito) }
    private val forma = Path()

    init {
        contexto.withStyledAttributes(atributos, R.styleable.BarrasView) {
            barraAncho = getDimension(R.styleable.BarrasView_barraAncho, 0f)
            barraAlto = getDimension(R.styleable.BarrasView_barraAlto, 0f)
            barraLinea = getDimension(R.styleable.BarrasView_barraLinea, 0f)
            letra.textSize = getDimension(R.styleable.BarrasView_android_textSize, letra.textSize)
            esquinas.fill(getDimension(R.styleable.BarrasView_barraRadio, 0f), toIndex = 4) // Solo las de arriba.
        }
    }

    fun mostrar(barras: List<Barra>) {
        columnas = barras.zip(alturas(barras.map { it.valor })) { barra, altura ->
            Columna(altura, preparar(barra.arriba), barra.abajo.map(::preparar))
        }
        elegida = 0
        requestLayout()
        invalidate()
    }

    /** El texto en sus líneas, tan ancho como la más larga. */
    private fun preparar(texto: CharSequence): StaticLayout? {
        if (texto.isEmpty()) return null
        val ancho = ceil(Layout.getDesiredWidth(texto, letra)).toInt()
        return StaticLayout.Builder.obtain(texto, 0, texto.length, letra, ancho)
            .setAlignment(Layout.Alignment.ALIGN_CENTER)
            .setIncludePad(false)
            .build()
    }

    private fun anchoTextos(forma: Int) =
        columnas.maxOfOrNull { max(it.arriba?.width ?: 0, it.formas[forma]?.width ?: 0) } ?: 0

    private val altoArriba get() = columnas.maxOfOrNull { alto(it.arriba) } ?: 0f
    private val altoAbajo get() = columnas.maxOfOrNull { alto(it.abajo) } ?: 0f

    private fun alto(texto: StaticLayout?) = if (texto == null) 0f else texto.height + espacioTexto

    /** Si no hay ningún monto tampoco hay barras, y no se guarda su lugar. */
    private val altoBarras get() = if (columnas.any { it.altura > 0 }) barraAlto else 0f

    /** Lo que ocupan todas si cada una tiene este ancho. */
    private fun anchoCon(columna: Float) =
        ceil(columnas.size * (columna + separacion) - separacion).toInt().coerceAtLeast(0)

    /** Lo que ocupan sin angostarse. Sirve para saber si entran al lado de un texto. */
    val anchoCompleto get() = anchoCon(max(barraAncho, anchoTextos(elegida).toFloat()))

    override fun onMeasure(widthMeasureSpec: Int, heightMeasureSpec: Int) {
        val formas = columnas.firstOrNull()?.formas.orEmpty().indices
        val anchos = formas.map { anchoCon(anchoTextos(it).toFloat()) }
        elegida = elegirForma(anchos, MeasureSpec.getSize(widthMeasureSpec))

        // Lo que se desliza no tiene un ancho máximo: ahí pide lo justo para que entren sus textos.
        val seDesliza = MeasureSpec.getMode(widthMeasureSpec) == MeasureSpec.UNSPECIFIED
        val ancho = if (seDesliza) anchos.getOrElse(elegida) { 0 } else anchoCompleto
        val alto = ceil(altoArriba + altoBarras + barraLinea + altoAbajo).toInt()
        setMeasuredDimension(resolveSize(ancho, widthMeasureSpec), resolveSize(alto, heightMeasureSpec))
    }

    override fun onDraw(canvas: Canvas) {
        super.onDraw(canvas)
        val paso = (width + separacion) / columnas.size
        val ancho = min(barraAncho, paso - separacion)
        val entranLosTextos = anchoTextos(elegida) + separacion / 2 <= paso
        val base = altoArriba + altoBarras
        canvas.drawRect(0f, base, width.toFloat(), base + barraLinea, linea)

        columnas.forEachIndexed { i, columna ->
            val centro = i * paso + (paso - separacion) / 2
            val alto = columna.altura * altoBarras
            if (alto > 0) dibujarBarra(canvas, centro, ancho, base - alto, base)
            if (entranLosTextos || i == 0 || i == columnas.lastIndex) {
                dibujarTexto(canvas, columna.arriba, centro, base - alto - alto(columna.arriba))
                dibujarTexto(canvas, columna.abajo, centro, base + barraLinea + espacioTexto)
            }
        }
    }

    /** El borde se dibuja por mitades a cada lado de la línea: por eso va medio grosor hacia adentro. */
    private fun dibujarBarra(canvas: Canvas, centro: Float, ancho: Float, arriba: Float, abajo: Float) {
        val medio = borde.strokeWidth / 2
        val lado = ancho / 2 - medio
        forma.rewind()
        forma.addRoundRect(centro - lado, arriba + medio, centro + lado, abajo - medio, esquinas, Path.Direction.CW)
        canvas.drawPath(forma, relleno)
        canvas.drawPath(forma, borde)
    }

    /** El primero y el último pueden ser más anchos que su barra: se corren para no salirse de la vista. */
    private fun dibujarTexto(canvas: Canvas, texto: StaticLayout?, centro: Float, arriba: Float) {
        if (texto == null) return
        val izquierda = (centro - texto.width / 2f).coerceAtMost(width - texto.width.toFloat()).coerceAtLeast(0f)
        canvas.withTranslation(izquierda, arriba) { texto.draw(this) }
    }
}
