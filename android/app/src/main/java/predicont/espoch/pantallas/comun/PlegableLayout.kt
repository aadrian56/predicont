package predicont.espoch.pantallas.comun

import android.content.Context
import android.graphics.Rect
import android.util.AttributeSet
import android.view.LayoutInflater
import android.view.View
import android.view.ViewGroup
import android.view.accessibility.AccessibilityNodeInfo
import android.widget.Button
import android.widget.LinearLayout
import androidx.core.content.withStyledAttributes
import androidx.core.view.ViewCompat
import androidx.core.view.doOnNextLayout
import androidx.core.view.isVisible
import predicont.espoch.R
import predicont.espoch.databinding.VistaPlegableBinding

/**
 * Una parte que se abre y se cierra al tocar su título. Lo que se pone adentro, en el XML, es su contenido; el título
 * va en `app:titulo`. Empieza cerrada y, al abrirse, la pantalla baja para mostrarla.
 */
class PlegableLayout(contexto: Context, atributos: AttributeSet?) : LinearLayout(contexto, atributos) {

    /** Dónde va lo que se pone adentro. Está en `null` solo mientras se arman las partes propias. */
    private var contenido: ViewGroup? = null
    private val vista: VistaPlegableBinding

    var abierto = false
        private set

    init {
        orientation = VERTICAL
        setBackgroundResource(R.drawable.fondo_recuadro)
        clipToOutline = true // El efecto al tocar se recorta con las esquinas del recuadro.

        vista = VistaPlegableBinding.inflate(LayoutInflater.from(contexto), this)
        contenido = vista.plegableContenido
        contexto.withStyledAttributes(atributos, R.styleable.PlegableLayout) {
            vista.plegableNombre.text = getString(R.styleable.PlegableLayout_titulo)
        }
        vista.plegableTitulo.accessibilityDelegate = ComoBoton
        vista.plegableTitulo.setOnClickListener { cambiar() }
        decirEstado()
    }

    /** Todas las formas de agregar una vista pasan por aquí, también las del XML. */
    override fun addView(child: View?, index: Int, params: ViewGroup.LayoutParams?) {
        val lugar = contenido
        if (lugar == null) super.addView(child, index, params) else lugar.addView(child, index, params)
    }

    private fun cambiar() {
        abierto = !abierto
        vista.plegableContenido.isVisible = abierto
        vista.plegableFlecha.animate().rotation(if (abierto) 180f else 0f)
        decirEstado()
        // El contenido recién mide algo después de acomodarse la pantalla.
        if (abierto) doOnNextLayout { post(::ponerALaVista) }
    }

    /**
     * Se lo pide a la pantalla que lo contiene, sea ScrollView o NestedScrollView. Si no entra completo, el título
     * queda arriba.
     */
    private fun ponerALaVista() {
        if (!abierto) return
        val margen = (MARGEN * resources.displayMetrics.density).toInt()
        requestRectangleOnScreen(Rect(0, -margen, width, height + margen))
    }

    private fun decirEstado() {
        val estado = if (abierto) R.string.plegable_abierto else R.string.plegable_cerrado
        ViewCompat.setStateDescription(vista.plegableTitulo, context.getString(estado))
    }

    private object ComoBoton : AccessibilityDelegate() {
        override fun onInitializeAccessibilityNodeInfo(host: View, info: AccessibilityNodeInfo) {
            super.onInitializeAccessibilityNodeInfo(host, info)
            info.className = Button::class.java.name
        }
    }

    private companion object {
        /** Lo que queda libre entre el plegable y el borde de la pantalla, en dp. */
        const val MARGEN = 8
    }
}
