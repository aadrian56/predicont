package predicont.espoch.pantallas.confiabilidad

import android.content.Context
import android.graphics.Canvas
import android.graphics.Paint
import android.graphics.Rect
import android.view.View
import androidx.recyclerview.widget.RecyclerView
import kotlin.math.ceil
import predicont.espoch.R
import predicont.espoch.datos.remoto.PeriodoTendencia

/**
 * La línea de tendencia, encima de las barras. Se dibuja sobre toda la lista y no en cada barra: así es una sola recta y
 * se desliza con ellas. Va del primer valor al último, sin pasar por los del medio, porque la API los entrega
 * redondeados a entero y la quebrarían.
 */
class LineaTendencia(contexto: Context) : RecyclerView.ItemDecoration() {

    private val dp = contexto.resources.displayMetrics.density

    /** Va debajo, más gruesa: sin ella el amarillo no se distingue del blanco. */
    private val borde = pincel(contexto.getColor(R.color.grafito), GROSOR + 3)
    private val linea = pincel(contexto.getColor(R.color.amarillo), GROSOR)

    private var tendencia = emptyList<PeriodoTendencia>()
    private var escala = Escala(0, 0)
    private var ancho = 0

    private fun pincel(tono: Int, grosor: Float) = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = tono
        strokeWidth = grosor * dp
        strokeCap = Paint.Cap.ROUND
    }

    /** [ancho]: lo que mide cada barra, que es igual en todas. */
    fun medir(tendencia: List<PeriodoTendencia>, escala: Escala, ancho: Int) {
        this.tendencia = tendencia
        this.escala = escala
        this.ancho = ancho
    }

    /** Deja lugar para que la línea no se corte si llega hasta arriba. */
    override fun getItemOffsets(outRect: Rect, view: View, parent: RecyclerView, state: RecyclerView.State) {
        outRect.set(0, ceil(borde.strokeWidth / 2).toInt(), 0, 0)
    }

    override fun onDrawOver(canvas: Canvas, parent: RecyclerView, state: RecyclerView.State) {
        val visible = parent.getChildAt(0) ?: return
        val lugar = parent.getChildAdapterPosition(visible)
        if (lugar == RecyclerView.NO_POSITION || tendencia.size < 2) return
        val barra = visible.findViewById<BarraVendidaView>(R.id.barra)

        /** El centro de una barra, aunque no se vea. */
        fun x(i: Int) = visible.left + (i - lugar) * ancho + ancho / 2f
        fun y(i: Int) = visible.top + barra.top + barra.enPantalla(tendencia[i].tendencia, escala)

        val ultima = tendencia.lastIndex
        for (pincel in listOf(borde, linea)) canvas.drawLine(x(0), y(0), x(ultima), y(ultima), pincel)
    }

    private companion object {
        /** En dp. */
        const val GROSOR = 4f
    }
}
