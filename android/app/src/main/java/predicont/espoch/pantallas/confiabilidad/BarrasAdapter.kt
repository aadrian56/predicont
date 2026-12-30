package predicont.espoch.pantallas.confiabilidad

import android.content.Context
import android.text.TextPaint
import android.view.LayoutInflater
import android.view.View
import android.view.ViewGroup
import android.view.accessibility.AccessibilityNodeInfo
import android.widget.Button
import androidx.core.content.res.ResourcesCompat
import androidx.core.view.updateLayoutParams
import androidx.recyclerview.widget.DiffUtil
import androidx.recyclerview.widget.ListAdapter
import androidx.recyclerview.widget.RecyclerView
import kotlin.math.ceil
import kotlin.math.max
import predicont.espoch.R
import predicont.espoch.databinding.ItemBarraBinding
import predicont.espoch.datos.remoto.PeriodoTendencia
import predicont.espoch.pantallas.comun.etiquetaCorta
import predicont.espoch.pantallas.comun.leer

/** Una barra de la lista, con lo que la compara con las demás. Todas miden lo mismo de ancho. */
data class BarraVisible(
    val periodo: PeriodoTendencia,
    val elegida: Boolean,
    val escala: Escala,
    val ancho: Int,
    val unidad: String,
)

/** Una barra por periodo vendido. Se crean solo las que se ven, porque puede haber más de cien. */
class BarrasAdapter(private val alTocar: (PeriodoTendencia) -> Unit) :
    ListAdapter<BarraVisible, BarrasAdapter.Celda>(Diferencias) {

    override fun onCreateViewHolder(parent: ViewGroup, viewType: Int) =
        Celda(ItemBarraBinding.inflate(LayoutInflater.from(parent.context), parent, false), alTocar)

    override fun onBindViewHolder(holder: Celda, position: Int) = holder.mostrar(getItem(position))

    class Celda(private val vista: ItemBarraBinding, private val alTocar: (PeriodoTendencia) -> Unit) :
        RecyclerView.ViewHolder(vista.root) {

        init {
            vista.root.accessibilityDelegate = ComoBoton
        }

        fun mostrar(visible: BarraVisible) {
            val periodo = visible.periodo
            vista.root.updateLayoutParams { width = visible.ancho }
            vista.root.isSelected = visible.elegida
            vista.root.contentDescription = leida(vista.root.context, comparacion(periodo, visible.unidad))
            vista.root.setOnClickListener { alTocar(periodo) }
            vista.barra.mostrar(periodo.unidades, visible.escala, visible.elegida)
            vista.nombre.text = etiquetaCorta(periodo.etiqueta)
        }

        /** Lo mismo que se lee arriba de las barras, en una sola frase. */
        private fun leida(contexto: Context, comparacion: Comparacion) = with(comparacion) {
            "${contexto.leer(vendido)}. ${contexto.leer(tendencia)} ${contexto.leer(diferencia)}"
        }
    }

    private object ComoBoton : View.AccessibilityDelegate() {
        override fun onInitializeAccessibilityNodeInfo(host: View, info: AccessibilityNodeInfo) {
            super.onInitializeAccessibilityNodeInfo(host, info)
            info.className = Button::class.java.name
        }
    }

    private object Diferencias : DiffUtil.ItemCallback<BarraVisible>() {
        override fun areItemsTheSame(oldItem: BarraVisible, newItem: BarraVisible) =
            oldItem.periodo.numero == newItem.periodo.numero

        override fun areContentsTheSame(oldItem: BarraVisible, newItem: BarraVisible) = oldItem == newItem
    }

    companion object {
        /** Lo que mide cada barra: lo que pide el nombre más largo o, si sobra lugar, lo que las reparte. */
        fun ancho(periodos: List<PeriodoTendencia>, contexto: Context, disponible: Int): Int {
            val dp = contexto.resources.displayMetrics.density
            val letra = TextPaint().apply {
                typeface = ResourcesCompat.getFont(contexto, R.font.bricolage_seminegrita)
                textSize = contexto.resources.getDimension(R.dimen.confiabilidad_nombre_barra)
            }
            val nombre = periodos.maxOf { letra.measureText(etiquetaCorta(it.etiqueta)) } + MARGEN_NOMBRE * dp
            val justo = ceil(nombre.coerceIn(ANCHO_MINIMO * dp, ANCHO_MAXIMO * dp)).toInt()
            return max(justo, disponible / periodos.size)
        }

        // En dp. El mínimo es lo que Android recomienda para tocar bien.
        private const val ANCHO_MINIMO = 48
        private const val ANCHO_MAXIMO = 96
        private const val MARGEN_NOMBRE = 14
    }
}
