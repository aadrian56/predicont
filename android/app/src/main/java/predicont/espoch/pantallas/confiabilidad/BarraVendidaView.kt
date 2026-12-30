package predicont.espoch.pantallas.confiabilidad

import android.content.Context
import android.graphics.Canvas
import android.graphics.Paint
import android.graphics.Path
import android.util.AttributeSet
import android.view.View
import kotlin.math.min
import predicont.espoch.R

/**
 * La barra de un periodo vendido y su parte de la línea del 0, de donde nacen todas. Si la tendencia baja de 0, esa
 * línea queda más arriba y deja lugar debajo.
 */
class BarraVendidaView(contexto: Context, atributos: AttributeSet?) : View(contexto, atributos) {

    private var unidades = 0L
    private var escala = Escala(0, 0)

    private val dp = resources.displayMetrics.density
    private val esquinas = FloatArray(8).apply { fill(8 * dp, toIndex = 4) } // Solo las de arriba.
    private val forma = Path()
    private val relleno = Paint(Paint.ANTI_ALIAS_FLAG)
    private val base = Paint().apply { color = contexto.getColor(R.color.grafito) }

    fun mostrar(unidades: Long, escala: Escala, elegida: Boolean) {
        this.unidades = unidades
        this.escala = escala
        relleno.color = context.getColor(if (elegida) R.color.grafito else R.color.categoria_otras)
        invalidate()
    }

    override fun onDraw(canvas: Canvas) {
        super.onDraw(canvas)
        val grosor = BASE * dp
        val cero = enPantalla(0, escala)
        if (unidades > 0) {
            val mitad = min(width * PARTE_DEL_ANCHO, ANCHO_MAXIMO * dp) / 2
            forma.rewind()
            forma.addRoundRect(
                width / 2f - mitad, enPantalla(unidades, escala), width / 2f + mitad, cero, esquinas, Path.Direction.CW,
            )
            canvas.drawPath(forma, relleno)
        }
        canvas.drawRect(0f, cero, width.toFloat(), cero + grosor, base)
    }

    /** A qué distancia del borde de arriba va un valor. Abajo queda lugar para la línea del 0. */
    fun enPantalla(valor: Long, escala: Escala): Float = (height - BASE * dp) * (1 - escala.altura(valor))

    private companion object {
        const val PARTE_DEL_ANCHO = 0.62f
        const val ANCHO_MAXIMO = 48f

        /** El grosor de la línea del 0. */
        const val BASE = 2f
    }
}
