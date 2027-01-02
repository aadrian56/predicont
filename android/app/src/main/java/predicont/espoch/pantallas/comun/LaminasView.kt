package predicont.espoch.pantallas.comun

import android.animation.ValueAnimator
import android.content.Context
import android.util.AttributeSet
import android.view.LayoutInflater
import android.view.ViewGroup
import android.widget.LinearLayout
import androidx.core.view.children
import androidx.core.view.isInvisible
import androidx.recyclerview.widget.RecyclerView
import androidx.viewpager2.widget.ViewPager2
import predicont.espoch.R
import predicont.espoch.databinding.PaginaLaminaBinding
import predicont.espoch.databinding.PuntoLaminaBinding
import predicont.espoch.databinding.VistaLaminasBinding

/** Las láminas con sus puntos. Pasan solas cada 4 segundos, al deslizarlas o al tocar un punto. */
class LaminasView(contexto: Context, atributos: AttributeSet?) : LinearLayout(contexto, atributos) {

    private val vista = VistaLaminasBinding.inflate(LayoutInflater.from(contexto), this)
    private var cantidad = 0
    private var conElDedo = false
    private val pasar = Runnable { vista.paginas.currentItem = (vista.paginas.currentItem + 1) % cantidad }

    init {
        orientation = VERTICAL
        vista.paginas.registerOnPageChangeCallback(object : ViewPager2.OnPageChangeCallback() {

            override fun onPageSelected(position: Int) {
                vista.puntos.children.forEachIndexed { i, punto ->
                    punto.isSelected = i == position
                    punto.requestLayout() // El elegido es más ancho.
                }
                contar()
            }

            /** Mientras el dedo la mueve no pasa sola. Al soltarla, los 4 segundos empiezan otra vez. */
            override fun onPageScrollStateChanged(state: Int) {
                if (state == ViewPager2.SCROLL_STATE_DRAGGING) {
                    conElDedo = true
                    removeCallbacks(pasar)
                } else if (state == ViewPager2.SCROLL_STATE_IDLE && conElDedo) {
                    conElDedo = false
                    contar()
                }
            }
        })
    }

    fun mostrar(laminas: List<Lamina>) {
        cantidad = laminas.size
        vista.puntos.removeAllViews()
        laminas.forEachIndexed { posicion, lamina ->
            val punto = PuntoLaminaBinding.inflate(LayoutInflater.from(context), vista.puntos, true).root
            punto.contentDescription = context.getString(lamina.titulo)
            punto.isSelected = posicion == 0
            punto.setOnClickListener { vista.paginas.currentItem = posicion }
        }
        vista.paginas.adapter = Paginas(laminas)
    }

    /** Empieza a contar los 4 segundos, salvo que el teléfono tenga desactivadas las animaciones. */
    private fun contar() {
        removeCallbacks(pasar)
        if (cantidad > 1 && isShown && ValueAnimator.areAnimatorsEnabled()) postDelayed(pasar, 4_000)
    }

    /** Si la pantalla no se ve, no hace falta pasarlas. */
    override fun onVisibilityAggregated(isVisible: Boolean) {
        super.onVisibilityAggregated(isVisible)
        if (isVisible) contar() else removeCallbacks(pasar)
    }

    /**
     * Cuando falta espacio, primero se achica el dibujo. Con el teclado abierto puede no entrar ni
     * el texto: entonces se ocultan.
     */
    override fun onSizeChanged(w: Int, h: Int, oldw: Int, oldh: Int) {
        super.onSizeChanged(w, h, oldw, oldh)
        val noEntran = h < resources.getDimensionPixelSize(R.dimen.laminas_alto_minimo)
        vista.paginas.isInvisible = noEntran
        vista.puntos.isInvisible = noEntran
    }

    private class Pagina(val vista: PaginaLaminaBinding) : RecyclerView.ViewHolder(vista.root)

    private class Paginas(private val laminas: List<Lamina>) : RecyclerView.Adapter<Pagina>() {

        override fun getItemCount() = laminas.size

        /** Si el dibujo queda tan chico que no se distingue, solo se ven los textos. */
        override fun onCreateViewHolder(parent: ViewGroup, viewType: Int): Pagina {
            val pagina = PaginaLaminaBinding.inflate(LayoutInflater.from(parent.context), parent, false)
            val minimo = parent.resources.getDimensionPixelSize(R.dimen.lamina_dibujo_minimo)
            pagina.dibujo.addOnLayoutChangeListener { dibujo, _, arriba, _, abajo, _, _, _, _ ->
                dibujo.isInvisible = abajo - arriba < minimo
            }
            return Pagina(pagina)
        }

        override fun onBindViewHolder(holder: Pagina, position: Int) {
            val lamina = laminas[position]
            holder.vista.dibujo.setImageResource(lamina.dibujo)
            holder.vista.titulo.setText(lamina.titulo)
            holder.vista.texto.setText(lamina.texto)
        }
    }
}
