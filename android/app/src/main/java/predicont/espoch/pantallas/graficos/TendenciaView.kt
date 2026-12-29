package predicont.espoch.pantallas.graficos

import android.annotation.SuppressLint
import android.content.Context
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.DashPathEffect
import android.graphics.Paint
import android.graphics.Path
import android.graphics.drawable.Drawable
import android.graphics.drawable.GradientDrawable
import android.text.TextPaint
import android.util.AttributeSet
import android.util.TypedValue
import android.view.MotionEvent
import android.view.ViewConfiguration
import androidx.annotation.ColorInt
import androidx.appcompat.content.res.AppCompatResources
import androidx.core.content.res.ResourcesCompat
import androidx.core.graphics.ColorUtils
import com.github.mikephil.charting.charts.LineChart
import com.github.mikephil.charting.components.AxisBase
import com.github.mikephil.charting.components.YAxis.AxisDependency
import com.github.mikephil.charting.data.Entry
import com.github.mikephil.charting.data.LineData
import com.github.mikephil.charting.data.LineDataSet
import com.github.mikephil.charting.formatter.IFillFormatter
import com.github.mikephil.charting.formatter.ValueFormatter
import kotlin.math.abs
import kotlin.math.ceil
import kotlin.math.max
import kotlin.math.roundToInt
import predicont.espoch.R
import predicont.espoch.pantallas.comun.entero

/**
 * El gráfico de la tendencia. MPAndroidChart dibuja el eje de unidades, las dos líneas y su relleno. Encima se
 * dibujan aquí la línea vertical del periodo elegido, los puntos y los nombres de los periodos.
 */
class TendenciaView(contexto: Context, atributos: AttributeSet?) : LineChart(contexto, atributos) {

    /** Se llama al tocar un periodo, o al pasar a otro con el dedo, con su número. */
    var alElegir: (Int) -> Unit = {}

    private var tendencia: Tendencia? = null
    private var marcas = listOf<Long>()
    private var nombres = listOf<Nombre>()

    private class Nombre(val texto: String, val ancho: Float)

    private val dp = resources.displayMetrics.density
    private val grafito = contexto.getColor(R.color.grafito)
    private val oliva = contexto.getColor(R.color.oliva)

    private val letraNombre = letra(R.font.bricolage_media, tamano = 14f, contexto.getColor(R.color.texto_ayuda))
    private val letraElegido = letra(R.font.bricolage_negrita, tamano = 14f, contexto.getColor(R.color.blanco))
    private val letraMarca = letra(R.font.bricolage_grotesque, tamano = 13f, contexto.getColor(R.color.texto_ayuda))

    private val rellenoVendido = degradado(grafito, desde = 0.38f)
    private val rellenoPorVender = degradado(contexto.getColor(R.color.amarillo), desde = 0.95f)

    private val puntoVendido = checkNotNull(AppCompatResources.getDrawable(contexto, R.drawable.punto_vendido))
    private val puntoPorVender = checkNotNull(AppCompatResources.getDrawable(contexto, R.drawable.punto_por_vender))

    private val fondoElegido = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = grafito }
    private val guia = Path()
    private val trazoGuia = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        style = Paint.Style.STROKE
        strokeWidth = 1.5f * dp
        color = grafito
        pathEffect = DashPathEffect(floatArrayOf(3 * dp, 3 * dp), 0f)
    }

    private val altoRecuadro = letraElegido.descent() - letraElegido.ascent() + 7 * dp
    private val altoNombres = ESPACIO_RECUADRO * dp + altoRecuadro

    init {
        // El dedo lo atiende onTouchEvent.
        setTouchEnabled(false)
        description.isEnabled = false
        legend.isEnabled = false
        axisRight.isEnabled = false
        setNoDataText("")

        // El margen de la izquierda se suma a lo que ocupan las marcas y su separación.
        minOffset = 0f
        setExtraOffsets(MARGEN - SEPARACION_MARCAS, ARRIBA, MARGEN, altoNombres / dp)

        xAxis.setDrawLabels(false)
        xAxis.setDrawGridLines(false)
        xAxis.setDrawAxisLine(false)

        rendererLeftYAxis.paintAxisLabels.typeface = letraMarca.typeface
        axisLeft.apply {
            axisMinimum = 0f
            setLabelCount(4, true)
            valueFormatter = Marcas()
            typeface = letraMarca.typeface
            textSize = letraMarca.textSize / dp
            textColor = letraMarca.color
            xOffset = SEPARACION_MARCAS
            gridColor = contexto.getColor(R.color.borde)
            gridLineWidth = 1f
            setDrawAxisLine(false)
            setDrawZeroLine(true)
            zeroLineColor = contexto.getColor(R.color.sin_proyeccion_borde)
            zeroLineWidth = 1f
        }

        renderer.paintRender.strokeCap = Paint.Cap.ROUND
    }

    fun mostrar(tendencia: Tendencia) {
        val puntos = tendencia.puntos
        this.tendencia = tendencia
        nombres = puntos.map { punto -> nombreEnEje(punto.etiqueta).let { Nombre(it, letraNombre.measureText(it)) } }

        marcas = marcas(puntos.maxOf { it.unidades ?: 0 })
        axisLeft.axisMaximum = marcas.last().toFloat()
        // Medio periodo a cada lado, para que el primero y el último no queden en el borde.
        xAxis.axisMinimum = puntos.first().numero - 0.5f
        xAxis.axisMaximum = puntos.last().numero + 0.5f

        val porVender = linea(tendencia.lineaPorVender, oliva, rellenoPorVender)
        porVender.enableDashedLine(7 * dp, 5 * dp, 0f)
        data = LineData(linea(tendencia.lineaVendida, grafito, rellenoVendido), porVender)
        invalidate()
    }

    private fun linea(puntos: List<Punto>, @ColorInt color: Int, relleno: Drawable): LineDataSet {
        val entradas = puntos.mapNotNull { punto ->
            punto.unidades?.let { Entry(punto.numero.toFloat(), it.toFloat()) }
        }
        return LineDataSet(entradas, "").apply {
            this.color = color
            lineWidth = 2.5f
            setDrawCircles(false)
            setDrawValues(false)
            setDrawFilled(true)
            fillDrawable = relleno
            fillFormatter = IFillFormatter { _, _ -> 0f }
        }
    }

    /** Las marcas salen de la lista: el gráfico guarda sus números con menos cifras y podrían cambiar. */
    private inner class Marcas : ValueFormatter() {
        override fun getAxisLabel(value: Float, axis: AxisBase): String =
            entero(marcas[(value / marcas.last() * marcas.lastIndex).roundToInt()])
    }

    /** El alto sale de sus partes, para que nada se monte si la letra del teléfono es grande. */
    override fun onMeasure(widthMeasureSpec: Int, heightMeasureSpec: Int) {
        val entreMarcas = max(ENTRE_MARCAS * dp, letraMarca.fontSpacing)
        val alto = ARRIBA * dp + 3 * entreMarcas + altoNombres
        setMeasuredDimension(getDefaultSize(0, widthMeasureSpec), resolveSize(ceil(alto).toInt(), heightMeasureSpec))
    }

    override fun onDraw(canvas: Canvas) {
        super.onDraw(canvas)
        val tendencia = tendencia ?: return
        dibujarGuia(canvas, tendencia.elegido)
        dibujarNombres(canvas, tendencia)
        // Al final, para que el recuadro del nombre no tape el punto cuando vale 0.
        dibujarPuntos(canvas, tendencia)
    }

    private fun lugarDe(punto: Punto) =
        getPixelForValues(punto.numero.toFloat(), (punto.unidades ?: 0).toFloat(), AxisDependency.LEFT)

    /** La línea vertical del periodo elegido, hasta el recuadro de su nombre. */
    private fun dibujarGuia(canvas: Canvas, elegido: Punto) {
        val x = lugarDe(elegido).x.toFloat()
        guia.rewind()
        guia.moveTo(x, viewPortHandler.contentTop() - 10 * dp)
        guia.lineTo(x, viewPortHandler.contentBottom() + ESPACIO_RECUADRO * dp)
        canvas.drawPath(guia, trazoGuia)
    }

    /** El elegido va al final, para que ninguno lo tape. Con muchos periodos va solo, porque no entran. */
    private fun dibujarPuntos(canvas: Canvas, tendencia: Tendencia) {
        val puntos = if (tendencia.puntos.size <= MAXIMO_PUNTOS) tendencia.puntos - tendencia.elegido else emptyList()
        for (punto in puntos) dibujarPunto(canvas, punto, punto in tendencia.porVender, aumento = 1f)
        dibujarPunto(canvas, tendencia.elegido, tendencia.elegido in tendencia.porVender, aumento = 1.5f)
    }

    private fun dibujarPunto(canvas: Canvas, punto: Punto, porVender: Boolean, aumento: Float) {
        if (punto.unidades == null) return
        val lugar = lugarDe(punto)
        val dibujo = if (porVender) puntoPorVender else puntoVendido
        val medio = dibujo.intrinsicWidth * aumento / 2
        dibujo.setBounds(
            (lugar.x - medio).roundToInt(),
            (lugar.y - medio).roundToInt(),
            (lugar.x + medio).roundToInt(),
            (lugar.y + medio).roundToInt(),
        )
        dibujo.draw(canvas)
    }

    private fun dibujarNombres(canvas: Canvas, tendencia: Tendencia) {
        val puntos = tendencia.puntos
        val dentro = Lugar(4 * dp, width - 4 * dp)
        val arriba = viewPortHandler.contentBottom() + ESPACIO_RECUADRO * dp
        val base = arriba + (altoRecuadro - letraElegido.descent() - letraElegido.ascent()) / 2

        val elegido = nombres[puntos.indexOf(tendencia.elegido)].texto
        val centro = lugarDe(tendencia.elegido).x.toFloat()
        val recuadro = ubicar(centro, letraElegido.measureText(elegido) + 12 * dp, dentro)
        val abajo = arriba + altoRecuadro
        canvas.drawRoundRect(recuadro.desde, arriba, recuadro.hasta, abajo, 8 * dp, 8 * dp, fondoElegido)
        canvas.drawText(elegido, recuadro.desde + 6 * dp, base, letraElegido)

        val lugares = nombres.zip(puntos) { nombre, punto -> ubicar(lugarDe(punto).x.toFloat(), nombre.ancho, dentro) }
        for (i in nombresQueSeVen(lugares, recuadro, entreNombres = 6 * dp, alRecuadro = 4 * dp)) {
            canvas.drawText(nombres[i].texto, lugares[i].desde, base, letraNombre)
        }
    }

    /** Lo que hace el dedo. Se sabe apenas se aleja un poco de donde empezó. */
    private enum class Gesto { TOQUE, DE_LADO, HACIA_ABAJO }

    private var gesto = Gesto.TOQUE
    private var inicioX = 0f
    private var inicioY = 0f
    private val minimo = ViewConfiguration.get(contexto).scaledTouchSlop

    /**
     * Un toque o un arrastre de lado eligen el periodo. Si el dedo va hacia arriba o hacia abajo, se desliza la
     * pantalla y aquí no cambia nada.
     */
    @SuppressLint("ClickableViewAccessibility") // El gráfico no se lee en voz alta: lo dicen los textos de arriba.
    override fun onTouchEvent(event: MotionEvent): Boolean {
        when (event.actionMasked) {
            MotionEvent.ACTION_DOWN -> {
                gesto = Gesto.TOQUE
                inicioX = event.x
                inicioY = event.y
            }

            MotionEvent.ACTION_MOVE -> {
                val deLado = abs(event.x - inicioX)
                val haciaAbajo = abs(event.y - inicioY)
                if (gesto == Gesto.TOQUE && max(deLado, haciaAbajo) > minimo) {
                    gesto = if (deLado > haciaAbajo) Gesto.DE_LADO else Gesto.HACIA_ABAJO
                    // Desde aquí la pantalla ya no se desliza, aunque el dedo suba o baje.
                    if (gesto == Gesto.DE_LADO) parent.requestDisallowInterceptTouchEvent(true)
                }
                if (gesto == Gesto.DE_LADO) elegirEn(event.x)
            }

            MotionEvent.ACTION_UP -> if (gesto == Gesto.TOQUE) elegirEn(event.x)
        }
        return true
    }

    private fun elegirEn(x: Float) {
        val tendencia = tendencia ?: return
        val lugar = getValuesByTouchPoint(x, 0f, AxisDependency.LEFT).x.toFloat()
        val numero = masCercano(lugar, tendencia.puntos.map { it.numero })
        if (numero != tendencia.elegido.numero) alElegir(numero)
    }

    /** [tamano] va en sp, para que crezca con la letra del teléfono. */
    private fun letra(fuente: Int, tamano: Float, @ColorInt color: Int) = TextPaint(Paint.ANTI_ALIAS_FLAG).apply {
        typeface = ResourcesCompat.getFont(context, fuente)
        textSize = TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_SP, tamano, resources.displayMetrics)
        this.color = color
    }

    /** De arriba abajo: empieza con la opacidad de [desde] y casi se borra al llegar al 0. */
    private fun degradado(@ColorInt color: Int, desde: Float) = GradientDrawable(
        GradientDrawable.Orientation.TOP_BOTTOM,
        intArrayOf(conOpacidad(color, desde), conOpacidad(color, 0.04f)),
    )

    @ColorInt
    private fun conOpacidad(@ColorInt color: Int, opacidad: Float) =
        ColorUtils.setAlphaComponent(color, (opacidad * Color.alpha(Color.BLACK)).roundToInt())

    private companion object {
        // Las medidas de la maqueta, en dp.
        const val MARGEN = 12f
        const val ARRIBA = 14f
        const val ENTRE_MARCAS = 31.3f
        const val SEPARACION_MARCAS = 6f
        const val ESPACIO_RECUADRO = 7f

        /** En un celular de 360 dp, con más periodos los puntos se montarían. */
        const val MAXIMO_PUNTOS = 20
    }
}
