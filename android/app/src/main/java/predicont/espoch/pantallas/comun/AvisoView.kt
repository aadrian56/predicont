package predicont.espoch.pantallas.comun

import android.content.Context
import android.util.AttributeSet
import android.view.LayoutInflater
import androidx.core.view.isVisible
import androidx.core.widget.NestedScrollView
import predicont.espoch.R
import predicont.espoch.databinding.VistaAvisoBinding

/**
 * El recuadro de un [Aviso], con el botón "Reintentar". Ocupa como máximo la mitad del lugar que hay, para
 * que siempre se vean datos; si con la letra grande no entra, se desliza por dentro.
 */
class AvisoView(contexto: Context, atributos: AttributeSet?) : NestedScrollView(contexto, atributos) {

    private val vista = VistaAvisoBinding.inflate(LayoutInflater.from(contexto), this)

    fun alReintentar(accion: () -> Unit) = vista.reintentar.setOnClickListener { accion() }

    /** Sin aviso, no ocupa lugar. */
    fun mostrar(aviso: Aviso?) {
        isVisible = aviso != null
        if (aviso == null) return

        // Sin título todavía no falló nada: va en amarillo, no como un error.
        setBackgroundResource(if (aviso.titulo == null) R.drawable.fondo_aviso else R.drawable.fondo_mensaje)
        vista.icono.isVisible = aviso.sinInternet
        vista.titulo.mostrar(aviso.titulo)
        vista.avisoDetalle.mostrar(aviso.detalle)
        vista.reintentar.isVisible = aviso.reintento != Reintento.NO
        vista.reintentar.isEnabled = aviso.reintento == Reintento.LISTO
        vista.reintentar.alpha = if (vista.reintentar.isEnabled) 1f else DESACTIVADO
    }

    override fun onMeasure(widthMeasureSpec: Int, heightMeasureSpec: Int) {
        val mitad = MeasureSpec.getSize(heightMeasureSpec) / 2
        super.onMeasure(widthMeasureSpec, MeasureSpec.makeMeasureSpec(mitad, MeasureSpec.AT_MOST))
    }

    private companion object {
        /** Cuánto se ve el botón mientras se espera la respuesta. */
        const val DESACTIVADO = 0.5f
    }
}
