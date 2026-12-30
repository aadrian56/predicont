package predicont.espoch.pantallas.detalle

import android.content.Context
import android.util.AttributeSet
import android.view.View
import android.view.ViewGroup
import androidx.core.content.withStyledAttributes
import androidx.core.view.isGone
import kotlin.math.max
import kotlin.math.min
import predicont.espoch.R

/**
 * Dos vistas, una al lado de la otra si entran; si no, la segunda baja a otra línea. Con `alFinal`, la segunda va
 * siempre pegada a la derecha y la primera puede ocupar varias líneas a su lado.
 */
class DosPartesLayout(contexto: Context, atributos: AttributeSet?) : ViewGroup(contexto, atributos) {

    private var alFinal = false
    private var separacion = 0
    private var entreLineas = 0
    private var alLado = true

    init {
        contexto.withStyledAttributes(atributos, R.styleable.DosPartesLayout) {
            alFinal = getBoolean(R.styleable.DosPartesLayout_alFinal, false)
            separacion = getDimensionPixelSize(R.styleable.DosPartesLayout_separacion, 0)
            entreLineas = getDimensionPixelSize(R.styleable.DosPartesLayout_entreLineas, 0)
        }
    }

    private val primera get() = getChildAt(0)
    private val segunda get() = getChildAt(1)

    override fun onMeasure(widthMeasureSpec: Int, heightMeasureSpec: Int) {
        val hayLimite = MeasureSpec.getMode(widthMeasureSpec) != MeasureSpec.UNSPECIFIED
        val limite = if (hayLimite) MeasureSpec.getSize(widthMeasureSpec) else Int.MAX_VALUE / 2
        val libre = MeasureSpec.makeMeasureSpec(0, MeasureSpec.UNSPECIFIED)
        fun hasta(ancho: Int) = MeasureSpec.makeMeasureSpec(ancho, MeasureSpec.AT_MOST)

        primera.measure(libre, libre)
        val completa = primera.measuredWidth
        if (segunda.isGone) {
            alLado = true
            primera.measure(hasta(limite), libre)
            terminar(primera.measuredWidth, primera.measuredHeight, widthMeasureSpec, heightMeasureSpec)
            return
        }

        segunda.measure(libre, libre)
        val queda = limite - separacion - segunda.measuredWidth
        // A su lado, un texto puede partirse en líneas; pero con muy poco lugar quedaría una palabra en cada una.
        alLado = queda >= if (alFinal) min(completa, (limite * MINIMO).toInt()) else completa
        primera.measure(hasta(if (alLado) queda else limite), libre)
        if (!alLado) segunda.measure(hasta(limite), libre)

        if (alLado) {
            val ancho = primera.measuredWidth + separacion + segunda.measuredWidth
            terminar(ancho, max(primera.measuredHeight, segunda.measuredHeight), widthMeasureSpec, heightMeasureSpec)
        } else {
            val alto = primera.measuredHeight + entreLineas + segunda.measuredHeight
            terminar(max(primera.measuredWidth, segunda.measuredWidth), alto, widthMeasureSpec, heightMeasureSpec)
        }
    }

    private fun terminar(ancho: Int, alto: Int, anchoPedido: Int, altoPedido: Int) =
        setMeasuredDimension(resolveSize(ancho, anchoPedido), resolveSize(alto, altoPedido))

    override fun onLayout(changed: Boolean, l: Int, t: Int, r: Int, b: Int) {
        val alto = b - t
        fun centrar(vista: View, x: Int) {
            val y = (alto - vista.measuredHeight) / 2
            vista.layout(x, y, x + vista.measuredWidth, y + vista.measuredHeight)
        }

        when {
            segunda.isGone -> centrar(primera, 0)
            alLado -> {
                centrar(primera, 0)
                centrar(segunda, if (alFinal) r - l - segunda.measuredWidth else primera.measuredWidth + separacion)
            }
            else -> {
                primera.layout(0, 0, primera.measuredWidth, primera.measuredHeight)
                val y = primera.measuredHeight + entreLineas
                val x = if (alFinal) r - l - segunda.measuredWidth else 0
                segunda.layout(x, y, x + segunda.measuredWidth, y + segunda.measuredHeight)
            }
        }
    }

    private companion object {
        /** Lo menos que puede ocupar la primera, del ancho total, para que la segunda siga a su lado. */
        const val MINIMO = 0.42f
    }
}
