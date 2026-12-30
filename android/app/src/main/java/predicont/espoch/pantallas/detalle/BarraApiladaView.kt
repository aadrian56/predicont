package predicont.espoch.pantallas.detalle

import android.content.Context
import android.graphics.Canvas
import android.graphics.Paint
import android.graphics.Path
import android.util.AttributeSet
import android.view.View
import kotlin.math.max
import predicont.espoch.R
import predicont.espoch.pantallas.comun.colorCategoria

/** La barra de un periodo, partida por categorías: la primera va abajo. Todas las barras empiezan en 0. */
class BarraApiladaView(contexto: Context, atributos: AttributeSet?) : View(contexto, atributos) {

    private var tramos = emptyList<Tramo>()
    private var mayor = 0L

    private val dp = resources.displayMetrics.density
    private val esquinas = FloatArray(8).apply { fill(5 * dp, toIndex = 4) } // Solo las de arriba.
    private val rectas = FloatArray(8)
    private val forma = Path()
    private val relleno = Paint(Paint.ANTI_ALIAS_FLAG)

    /** Sin él, el amarillo casi no se distingue del blanco. */
    private val borde = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        style = Paint.Style.STROKE
        strokeWidth = dp
        color = contexto.getColor(R.color.borde_barra)
    }

    /** [mayor]: las unidades del periodo más alto, que llena toda la altura. */
    fun mostrar(tramos: List<Tramo>, mayor: Long) {
        this.tramos = tramos.filter { it.unidades > 0 }
        this.mayor = mayor
        invalidate()
    }

    override fun onDraw(canvas: Canvas) {
        super.onDraw(canvas)
        if (mayor <= 0) return
        var debajo = 0L
        tramos.forEachIndexed { i, tramo ->
            val abajo = altura(debajo)
            debajo += tramo.unidades
            // Entre un tramo y el siguiente queda una línea clara, si entra.
            val separacion = if (i == tramos.lastIndex) 0f else dp
            val arriba = max(altura(debajo), 0f)
            dibujar(canvas, tramo, minOf(arriba + separacion, max(abajo - dp, arriba)), abajo, i == tramos.lastIndex)
        }
    }

    private fun altura(unidades: Long) = height * (1 - unidades.toFloat() / mayor)

    /** El borde se dibuja por mitades a cada lado de la línea: por eso va medio grosor hacia adentro. */
    private fun dibujar(canvas: Canvas, tramo: Tramo, arriba: Float, abajo: Float, ultimo: Boolean) {
        relleno.color = tramo.posicion?.let(context::colorCategoria) ?: context.getColor(R.color.sin_proyeccion_fondo)
        val medio = borde.strokeWidth / 2
        val radios = if (ultimo && abajo - arriba > esquinas[0]) esquinas else rectas
        forma.rewind()
        forma.addRoundRect(medio, arriba + medio, width - medio, max(abajo - medio, arriba + medio), radios, Path.Direction.CW)
        canvas.drawPath(forma, relleno)
        canvas.drawPath(forma, borde)
    }
}
