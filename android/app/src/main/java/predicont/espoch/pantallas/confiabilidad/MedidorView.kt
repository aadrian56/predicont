package predicont.espoch.pantallas.confiabilidad

import android.content.Context
import android.graphics.Canvas
import android.graphics.Paint
import android.graphics.Path
import android.graphics.RectF
import android.text.TextPaint
import android.util.AttributeSet
import android.util.TypedValue
import android.view.View
import android.widget.LinearLayout
import android.widget.TextView
import androidx.annotation.ColorRes
import androidx.core.content.res.ResourcesCompat
import androidx.core.view.children
import androidx.core.view.isVisible
import java.math.BigDecimal
import kotlin.math.PI
import kotlin.math.ceil
import kotlin.math.cos
import kotlin.math.max
import kotlin.math.sin
import predicont.espoch.R
import predicont.espoch.pantallas.comun.Texto
import predicont.espoch.pantallas.comun.leer

/** El color de su zona, sobre el panel oscuro. */
@get:ColorRes
val Nivel.color: Int
    get() = when (this) {
        Nivel.ALTA -> R.color.zona_alta
        Nivel.MEDIA -> R.color.amarillo
        Nivel.BAJA -> R.color.zona_baja
    }

/**
 * El medidor: medio círculo que va de 0 a 1, con las zonas Baja, Media y Alta, la aguja en el R² y el porcentaje debajo.
 * Se dibuja del tamaño que piden sus textos, para que entren también con la letra del teléfono más grande.
 */
class MedidorView(contexto: Context, atributos: AttributeSet?) : View(contexto, atributos) {

    /** Una zona, con el nombre afuera del arco, a la mitad de lo que ocupa. */
    private class Zona(val nivel: Nivel, val nombre: String, val desde: Float, val hasta: Float) {
        val mitad = (desde + hasta) / 2
    }

    private val zonas = Nivel.entries.mapIndexed { i, nivel ->
        // La lista va de la más alta a la más baja: cada una termina donde empieza la anterior.
        val hasta = if (i == 0) 1f else Nivel.entries[i - 1].desde.toFloat()
        Zona(nivel, contexto.leer(nivel.nombre), nivel.desde.toFloat(), hasta)
    }

    private var r2: Float? = null
    private var nivel: Nivel? = null
    private var porcentaje = ""

    private val dp = resources.displayMetrics.density
    private val arco = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        style = Paint.Style.STROKE
        strokeWidth = GROSOR * dp
    }
    private val relleno = Paint(Paint.ANTI_ALIAS_FLAG)
    private val letra = letra(R.font.bricolage_media, LETRA_ZONA)
    private val letraElegida = letra(R.font.bricolage_negrita, LETRA_ZONA)
    private val letraPorcentaje = letra(R.font.bricolage_negrita, LETRA_PORCENTAJE).apply { textAlign = Paint.Align.CENTER }

    private var centroX = 0f
    private var centroY = 0f
    private val forma = Path()
    private val limites = RectF()

    private fun letra(fuente: Int, medida: Float) = TextPaint(Paint.ANTI_ALIAS_FLAG).apply {
        typeface = ResourcesCompat.getFont(context, fuente)
        textSize = TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_SP, medida, resources.displayMetrics)
        color = context.getColor(R.color.blanco)
    }

    /** Sin [r2] o sin [nivel], se ven las zonas sin la aguja. */
    fun mostrar(r2: BigDecimal?, nivel: Nivel?, porcentaje: String) {
        this.r2 = r2?.toFloat()?.coerceIn(0f, 1f).takeIf { nivel != null }
        this.nivel = nivel
        this.porcentaje = porcentaje
        contentDescription = nivel?.let {
            context.leer(Texto.Propio(R.string.confiabilidad_medidor, listOf(porcentaje, context.leer(it.nombre))))
        }
        requestLayout()
        invalidate()
    }

    /** Dónde queda un punto del medio círculo: el 0 está a la izquierda y el 1, a la derecha. */
    private fun x(valor: Float, radio: Float) = centroX - radio * dp * cos(valor * PI).toFloat()
    private fun y(valor: Float, radio: Float) = centroY - radio * dp * sin(valor * PI).toFloat()

    override fun onMeasure(widthMeasureSpec: Int, heightMeasureSpec: Int) {
        // Primero con el centro en 0: así cada medida es lo que hace falta a cada lado.
        centroX = 0f
        centroY = 0f
        val borde = (RADIO + GROSOR / 2) * dp
        var izquierda = borde
        var derecha = borde
        var arriba = borde
        for (zona in zonas) {
            val ancho = letraElegida.measureText(zona.nombre)
            val x = x(zona.mitad, RADIO_NOMBRES)
            if (zona.mitad < 0.5f) izquierda = max(izquierda, ancho - x) else derecha = max(derecha, x + ancho)
            arriba = max(arriba, -y(zona.mitad, RADIO_NOMBRES) - letra.fontMetrics.ascent)
        }
        val mitadPorcentaje = letraPorcentaje.measureText(porcentaje) / 2
        izquierda = max(izquierda, mitadPorcentaje)
        derecha = max(derecha, mitadPorcentaje)
        centroX = izquierda
        centroY = arriba
        val debajo = RADIO_EJE * dp + SEPARACION * dp + letraPorcentaje.fontMetrics.run { descent - ascent }
        setMeasuredDimension(ceil(izquierda + derecha).toInt(), ceil(arriba + debajo).toInt())
    }

    override fun onDraw(canvas: Canvas) {
        super.onDraw(canvas)
        val radio = RADIO * dp
        limites.set(centroX - radio, centroY - radio, centroX + radio, centroY + radio)
        for (zona in zonas) {
            // Entre una zona y la siguiente queda una línea del color del panel.
            val inicio = 180 + zona.desde * 180 + if (zona.desde > 0) CORTE else 0f
            val fin = 180 + zona.hasta * 180 - if (zona.hasta < 1) CORTE else 0f
            arco.color = context.getColor(zona.nivel.color)
            canvas.drawArc(limites, inicio, fin - inicio, false, arco)

            val pintura = if (zona.nivel == nivel) letraElegida else letra
            pintura.textAlign = if (zona.mitad < 0.5f) Paint.Align.RIGHT else Paint.Align.LEFT
            canvas.drawText(zona.nombre, x(zona.mitad, RADIO_NOMBRES), y(zona.mitad, RADIO_NOMBRES), pintura)
        }
        r2?.let { dibujarAguja(canvas, it) }

        val arribaDelTexto = centroY + (RADIO_EJE + SEPARACION) * dp
        canvas.drawText(porcentaje, centroX, arribaDelTexto - letraPorcentaje.fontMetrics.ascent, letraPorcentaje)
    }

    private fun dibujarAguja(canvas: Canvas, valor: Float) {
        forma.rewind()
        forma.moveTo(x(valor, LARGO_AGUJA), y(valor, LARGO_AGUJA))
        // Los otros dos lados de la aguja, a un cuarto de vuelta de la punta.
        forma.lineTo(x(valor - 0.5f, MITAD_AGUJA), y(valor - 0.5f, MITAD_AGUJA))
        forma.lineTo(x(valor + 0.5f, MITAD_AGUJA), y(valor + 0.5f, MITAD_AGUJA))
        forma.close()
        relleno.color = context.getColor(R.color.blanco)
        canvas.drawPath(forma, relleno)
        canvas.drawCircle(centroX, centroY, RADIO_EJE * dp, relleno)
        relleno.color = context.getColor(R.color.grafito)
        canvas.drawCircle(centroX, centroY, RADIO_PUNTO * dp, relleno)
    }

    private companion object {
        // Las medidas de la maqueta, en dp; las letras, en sp.
        const val RADIO = 66f
        const val GROSOR = 22f
        const val RADIO_NOMBRES = 84f
        const val LARGO_AGUJA = 62f
        const val MITAD_AGUJA = 7f
        const val RADIO_EJE = 9f
        const val RADIO_PUNTO = 3.5f
        const val SEPARACION = 4f
        const val LETRA_ZONA = 13f
        const val LETRA_PORCENTAJE = 18f

        /** La mitad de lo que separa dos zonas, en grados. */
        const val CORTE = 0.7f
    }
}

/** El medidor y, a su derecha, lo que significa. Si ahí no entra una palabra completa, va debajo. */
class MedidorConTexto(contexto: Context, atributos: AttributeSet?) : LinearLayout(contexto, atributos) {

    override fun onMeasure(widthMeasureSpec: Int, heightMeasureSpec: Int) {
        val libre = MeasureSpec.makeMeasureSpec(0, MeasureSpec.UNSPECIFIED)
        val medidor = getChildAt(0).apply { measure(libre, libre) }
        val textos = getChildAt(1) as LinearLayout
        val palabra = textos.children.filterIsInstance<TextView>().filter { it.isVisible }
            .maxOfOrNull { vista -> vista.text.split(' ').maxOf(vista.paint::measureText) } ?: 0f
        val juntos = medidor.measuredWidth + dividerDrawable.intrinsicWidth + ceil(palabra).toInt()
        orientation = if (juntos <= MeasureSpec.getSize(widthMeasureSpec)) HORIZONTAL else VERTICAL
        super.onMeasure(widthMeasureSpec, heightMeasureSpec)
    }
}
