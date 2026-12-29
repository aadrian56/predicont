package predicont.espoch.pantallas.detalle

import android.content.Context
import android.graphics.Canvas
import android.graphics.Paint
import android.graphics.Rect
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
import predicont.espoch.R
import predicont.espoch.databinding.ItemColumnaBinding
import predicont.espoch.pantallas.comun.entero
import predicont.espoch.pantallas.comun.etiquetaCorta
import predicont.espoch.pantallas.comun.leer

/** Una columna de la lista, con lo que la compara con las demás. Todas miden lo mismo de ancho. */
data class ColumnaVisible(
    val columna: Columna,
    val elegida: Boolean,
    /** Las unidades del periodo más alto. */
    val mayor: Long,
    val ancho: Int,
    val unidad: String,
)

/** Las barras que eligen el periodo. Se crean solo las que se ven, porque puede haber más de cien. */
class ColumnasAdapter(private val alTocar: (Columna) -> Unit) :
    ListAdapter<ColumnaVisible, ColumnasAdapter.Celda>(Diferencias) {

    override fun onCreateViewHolder(parent: ViewGroup, viewType: Int) =
        Celda(ItemColumnaBinding.inflate(LayoutInflater.from(parent.context), parent, false), alTocar)

    override fun onBindViewHolder(holder: Celda, position: Int) = holder.mostrar(getItem(position))

    class Celda(private val vista: ItemColumnaBinding, private val alTocar: (Columna) -> Unit) :
        RecyclerView.ViewHolder(vista.root) {

        init {
            vista.root.accessibilityDelegate = ComoBoton
        }

        fun mostrar(visible: ColumnaVisible) {
            val columna = visible.columna
            vista.root.updateLayoutParams { width = visible.ancho }
            vista.root.isSelected = visible.elegida
            vista.root.contentDescription = vista.root.context.leer(columna.leida(visible.unidad))
            vista.root.setOnClickListener { alTocar(columna) }

            vista.total.text = entero(columna.unidades)
            vista.periodo.text = etiquetaCorta(columna.etiqueta)
            vista.barra.mostrar(columna.tramos, visible.mayor)

            // El total va justo encima de su barra. Se baja sin cambiar el alto de la columna, que es igual en todas.
            val vacio = if (visible.mayor > 0) 1 - columna.unidades.toFloat() / visible.mayor else 1f
            vista.total.translationY = vacio * vista.barra.layoutParams.height
        }
    }

    private object ComoBoton : View.AccessibilityDelegate() {
        override fun onInitializeAccessibilityNodeInfo(host: View, info: AccessibilityNodeInfo) {
            super.onInitializeAccessibilityNodeInfo(host, info)
            info.className = Button::class.java.name
        }
    }

    private object Diferencias : DiffUtil.ItemCallback<ColumnaVisible>() {
        override fun areItemsTheSame(oldItem: ColumnaVisible, newItem: ColumnaVisible) =
            oldItem.columna.numero == newItem.columna.numero

        override fun areContentsTheSame(oldItem: ColumnaVisible, newItem: ColumnaVisible) = oldItem == newItem
    }
}

/**
 * Los dos grupos de barras: el título de cada uno y, detrás de lo que está por vender, un fondo amarillo pálido. El
 * título se queda a la vista mientras se desliza su grupo.
 */
class Grupos(contexto: Context) : RecyclerView.ItemDecoration() {

    private val dp = contexto.resources.displayMetrics.density
    private val entreGrupos = (8 * dp).toInt()
    private val titulos = listOf(R.string.detalle_ya_vendido, R.string.detalle_por_vender).map(contexto::getString)
    private val fondo = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = contexto.getColor(R.color.por_vender_fondo) }
    private val letra = TextPaint(Paint.ANTI_ALIAS_FLAG).apply {
        typeface = ResourcesCompat.getFont(contexto, R.font.bricolage_seminegrita)
        color = contexto.getColor(R.color.texto)
        textSize = contexto.resources.getDimension(R.dimen.detalle_titulo_grupo)
        textAlign = Paint.Align.CENTER
    }
    private val altoLetra = letra.fontMetrics.descent - letra.fontMetrics.ascent
    private val altoTitulo = ceil(altoLetra + 14 * dp).toInt()

    private var columnas = emptyList<Columna>()
    private var ancho = 0

    /** Lo que se deja a la vista antes del periodo elegido: el anterior, y lugar para que se lea su título. */
    var antesDelElegido = 0
        private set

    /** Guarda las barras y devuelve cuánto mide cada una: lo que piden sus textos o, si sobra lugar, lo que las reparte. */
    fun medir(columnas: List<Columna>, contexto: Context, disponible: Int): Int {
        val recursos = contexto.resources
        val pinturaTotal = TextPaint(letra).apply {
            typeface = ResourcesCompat.getFont(contexto, R.font.bricolage_negrita)
            textSize = recursos.getDimension(R.dimen.detalle_total_barra)
        }
        val textos = columnas.maxOf {
            maxOf(pinturaTotal.measureText(entero(it.unidades)) + 6 * dp, letra.measureText(etiquetaCorta(it.etiqueta)) + 14 * dp)
        }
        // Un grupo de una o dos barras también tiene que dar lugar a su título.
        val porTitulo = columnas.groupBy { it.porVender }.maxOf { (porVender, suyas) ->
            (letra.measureText(titulos[if (porVender) 1 else 0]) + 12 * dp) / suyas.size
        }
        val separacion = if (columnas.any { it.porVender } && columnas.any { !it.porVender }) entreGrupos else 0
        val justo = maxOf(textos.coerceIn(48 * dp, 96 * dp), porTitulo)
        this.columnas = columnas
        ancho = maxOf(ceil(justo).toInt(), (disponible - separacion) / columnas.size)
        antesDelElegido = maxOf(ancho, ceil(letra.measureText(titulos[0]) + 12 * dp).toInt())
        return ancho
    }

    override fun getItemOffsets(outRect: Rect, view: View, parent: RecyclerView, state: RecyclerView.State) {
        val lugar = parent.getChildAdapterPosition(view)
        val empiezaOtro = lugar in 1..columnas.lastIndex && columnas[lugar].porVender != columnas[lugar - 1].porVender
        outRect.set(if (empiezaOtro) entreGrupos else 0, altoTitulo, 0, 0)
    }

    override fun onDraw(canvas: Canvas, parent: RecyclerView, state: RecyclerView.State) {
        val primera = parent.getChildAt(0) ?: return
        val lugar = parent.getChildAdapterPosition(primera)
        if (lugar !in columnas.indices) return
        val inicioPorVender = columnas.indexOfFirst { it.porVender }

        /** Dónde empieza una columna, aunque no se vea. */
        fun izquierda(i: Int): Float {
            val cruza = when {
                inicioPorVender <= 0 -> 0
                i >= inicioPorVender && lugar < inicioPorVender -> entreGrupos
                i < inicioPorVender && lugar >= inicioPorVender -> -entreGrupos
                else -> 0
            }
            return primera.left + (i - lugar) * ancho.toFloat() + cruza
        }

        for (porVender in listOf(false, true)) {
            val suyas = columnas.indices.filter { columnas[it].porVender == porVender }
            if (suyas.isEmpty()) continue
            val desde = izquierda(suyas.first())
            val hasta = izquierda(suyas.last()) + ancho
            if (hasta <= 0 || desde >= parent.width) continue

            if (porVender) canvas.drawRoundRect(desde, 0f, hasta, parent.height.toFloat(), 10 * dp, 10 * dp, fondo)
            val titulo = titulos[if (porVender) 1 else 0]
            val mitad = letra.measureText(titulo) / 2 + 6 * dp
            val alCentro = (maxOf(desde, 0f) + minOf(hasta, parent.width.toFloat())) / 2
            val centro = alCentro.coerceIn(desde + mitad, maxOf(desde + mitad, hasta - mitad))
            canvas.drawText(titulo, centro, 7 * dp - letra.fontMetrics.ascent, letra)
        }
    }
}
