package predicont.espoch.pantallas.graficos

import android.annotation.SuppressLint
import android.content.Context
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.util.AttributeSet
import android.view.MotionEvent
import android.view.ViewConfiguration
import android.widget.LinearLayout
import androidx.annotation.ColorInt
import com.github.mikephil.charting.charts.PieChart
import com.github.mikephil.charting.data.PieData
import com.github.mikephil.charting.data.PieDataSet
import com.github.mikephil.charting.data.PieEntry
import com.github.mikephil.charting.highlight.Highlight
import com.github.mikephil.charting.interfaces.datasets.IPieDataSet
import com.github.mikephil.charting.renderer.PieChartRenderer
import kotlin.math.hypot
import predicont.espoch.R
import predicont.espoch.pantallas.comun.colorCategoria

/** El color de su categoría. La que se saca de "Otras" para elegirla lleva otro gris, más oscuro. */
@ColorInt
fun Context.colorDe(parte: Parte): Int {
    val sacadaDeOtras = parte.categoriaId != null && parte.posicion >= PRIMERA_DE_OTRAS
    return if (sacadaDeOtras) getColor(R.color.categoria_de_otras) else colorCategoria(parte.posicion)
}

/**
 * El círculo. MPAndroidChart dibuja las partes y agranda la elegida. Aquí se agrega el borde del amarillo y se
 * atiende el dedo.
 */
class CirculoView(contexto: Context, atributos: AttributeSet?) : PieChart(contexto, atributos) {

    /** Se llama al tocar una parte. */
    var alElegir: (Parte) -> Unit = {}

    private var partes = emptyList<Parte>()

    init {
        // El dedo lo atiende onTouchEvent.
        setTouchEnabled(false)
        isRotationEnabled = false
        description.isEnabled = false
        legend.isEnabled = false
        setNoDataText("")
        setDrawEntryLabels(false)

        minOffset = MARGEN
        holeRadius = 100 * RADIO_HUECO / RADIO
        transparentCircleRadius = 0f
        setHoleColor(Color.TRANSPARENT)
        renderer = ConBorde()
    }

    fun mostrar(partes: List<Parte>) {
        if (partes == this.partes) return
        this.partes = partes

        val conjunto = PieDataSet(partes.map { PieEntry(it.valor.toFloat()) }, "")
        conjunto.colors = partes.map(::relleno)
        conjunto.sliceSpace = SEPARACION
        conjunto.selectionShift = AUMENTO
        conjunto.setDrawValues(false)
        data = PieData(conjunto)

        // Se indica siempre, porque la librería recuerda la elegida de antes.
        val elegida = partes.indexOfFirst { it.estado == Parte.Estado.ELEGIDA }
        highlightValues(if (elegida >= 0) arrayOf(Highlight(elegida.toFloat(), 0f, 0)) else null)
    }

    @ColorInt
    private fun relleno(parte: Parte): Int = when (parte.estado) {
        Parte.Estado.EN_GRIS -> context.getColor(R.color.categoria_sin_elegir)
        else -> context.colorDe(parte)
    }

    /** La librería no dibuja bordes: se repite el dibujo solo con las líneas, y sin color en las que no lo llevan. */
    private inner class ConBorde : PieChartRenderer(this@CirculoView, animator, viewPortHandler) {

        private val amarillo = context.getColor(R.color.amarillo)
        private val borde = context.getColor(R.color.borde_barra)

        init {
            mRenderPaint.strokeWidth = resources.displayMetrics.density
        }

        override fun drawDataSet(c: Canvas, dataSet: IPieDataSet) {
            super.drawDataSet(c, dataSet)
            soloLineas { super.drawDataSet(c, dataSet) }
        }

        override fun drawHighlighted(c: Canvas, indices: Array<Highlight>) {
            super.drawHighlighted(c, indices)
            soloLineas { super.drawHighlighted(c, indices) }
        }

        private inline fun soloLineas(dibujar: () -> Unit) {
            val conjunto = data.dataSet as PieDataSet
            val rellenos = conjunto.colors
            conjunto.colors = rellenos.map { if (it == amarillo) borde else Color.TRANSPARENT }
            mRenderPaint.style = Paint.Style.STROKE
            dibujar()
            mRenderPaint.style = Paint.Style.FILL
            conjunto.colors = rellenos
        }
    }

    private var inicioX = 0f
    private var inicioY = 0f
    private val minimo = ViewConfiguration.get(contexto).scaledTouchSlop

    /** Solo cuenta un toque. Si el dedo va hacia arriba o hacia abajo, se desliza la pantalla y aquí no cambia nada. */
    @SuppressLint("ClickableViewAccessibility") // El círculo no se lee en voz alta: la lista dice lo mismo y elige igual.
    override fun onTouchEvent(event: MotionEvent): Boolean {
        when (event.actionMasked) {
            MotionEvent.ACTION_DOWN -> {
                inicioX = event.x
                inicioY = event.y
            }

            MotionEvent.ACTION_UP ->
                if (hypot(event.x - inicioX, event.y - inicioY) <= minimo) parteEn(event.x, event.y)?.let(alElegir)
        }
        return true
    }

    /** La parte que está debajo del dedo. En el hueco y fuera del círculo no hay ninguna. */
    private fun parteEn(x: Float, y: Float): Parte? {
        val delCentro = distanceToCenter(x, y) / resources.displayMetrics.density
        if (delCentro < RADIO_HUECO || delCentro > RADIO + AUMENTO) return null
        return partes.getOrNull(getIndexForAngle(getAngleForPoint(x, y)))
    }

    private companion object {
        // Las medidas de la maqueta, en dp: un círculo de 160, con la parte elegida más grande.
        const val RADIO = 71f
        const val RADIO_HUECO = 46f
        const val AUMENTO = 7f
        const val MARGEN = 80f - RADIO - AUMENTO
        const val SEPARACION = 1.7f
    }
}

/** El círculo y, a su derecha, la lista. Si la lista no entra ahí, va debajo y a todo lo ancho. */
class CirculoConLista(contexto: Context, atributos: AttributeSet?) : LinearLayout(contexto, atributos) {

    /** Lo que ocupa la fila más ancha que puede llevar la lista. */
    var anchoFila = 0
        set(valor) {
            field = valor
            requestLayout()
        }

    override fun onMeasure(widthMeasureSpec: Int, heightMeasureSpec: Int) {
        val juntos = getChildAt(0).layoutParams.width + dividerDrawable.intrinsicWidth + anchoFila
        orientation = if (juntos <= MeasureSpec.getSize(widthMeasureSpec)) HORIZONTAL else VERTICAL
        super.onMeasure(widthMeasureSpec, heightMeasureSpec)
    }
}
