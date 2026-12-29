package predicont.espoch.pantallas.empresas

import android.text.Layout
import android.text.SpannableString
import android.text.Spanned
import android.text.TextPaint
import android.text.style.RelativeSizeSpan
import android.view.LayoutInflater
import android.view.ViewGroup
import android.view.ViewGroup.LayoutParams.MATCH_PARENT
import android.view.ViewGroup.LayoutParams.WRAP_CONTENT
import android.widget.LinearLayout
import android.widget.TextView
import androidx.core.view.isVisible
import androidx.core.view.updateLayoutParams
import androidx.core.widget.TextViewCompat
import androidx.recyclerview.widget.DiffUtil
import androidx.recyclerview.widget.ListAdapter
import androidx.recyclerview.widget.RecyclerView
import java.math.BigDecimal
import predicont.espoch.R
import predicont.espoch.databinding.ItemEmpresaBinding
import predicont.espoch.datos.remoto.Empresa
import predicont.espoch.datos.remoto.Resumen
import predicont.espoch.pantallas.comun.Barra
import predicont.espoch.pantallas.comun.Texto
import predicont.espoch.pantallas.comun.conMoneda
import predicont.espoch.pantallas.comun.etiquetaCorta
import predicont.espoch.pantallas.comun.monto
import predicont.espoch.pantallas.comun.mostrar
import predicont.espoch.pantallas.comun.porcentaje
import predicont.espoch.pantallas.comun.seEsperaVender

/**
 * Una empresa de la lista. Sin [resumen] se ve solo su nombre: todavía no llega, falló o no hay
 * proyección. El cuadro de las iniciales alterna entre amarillo y negro.
 */
data class Tarjeta(val empresa: Empresa, val resumen: Resumen?, val amarilla: Boolean)

/** La última línea de una tarjeta. [sube]: `true` si las ventas crecen y `false` si bajan. */
data class UltimaLinea(val texto: Texto, val sube: Boolean? = null)

/** Cuánto crecen las ventas del primer al último periodo o, si no hay montos, qué es lo que falta. */
fun ultimaLinea(resumen: Resumen): UltimaLinea? {
    val crecimiento = resumen.indicadores.crecimientoVentasNetas
    return when {
        resumen.totales.ventasNetas == null -> resumen.mensaje?.let { UltimaLinea(Texto.DeLaApi(it)) }
        resumen.periodos.size == 1 -> null
        crecimiento == null -> UltimaLinea(con(R.string.empresas_crecimiento, null))
        crecimiento.signum() > 0 -> UltimaLinea(con(R.string.empresas_crece, crecimiento), sube = true)
        crecimiento.signum() < 0 -> UltimaLinea(con(R.string.empresas_baja, crecimiento.negate()), sube = false)
        else -> UltimaLinea(Texto.Propio(R.string.empresas_igual))
    }
}

private fun con(texto: Int, crecimiento: BigDecimal?) = Texto.Propio(texto, listOf(porcentaje(crecimiento)))

/** Las de las dos primeras palabras: "MN" para "Mi Negocio". Un guion suelto no es una palabra. */
fun iniciales(nombre: String): String =
    nombre.split(" ").mapNotNull { palabra -> palabra.firstOrNull { it.isLetterOrDigit() } }
        .take(2).joinToString("").uppercase()

/** Las tarjetas de "Mis empresas". */
class EmpresasAdapter(private val alTocar: (Empresa) -> Unit) :
    ListAdapter<Tarjeta, EmpresasAdapter.Fila>(Diferencias) {

    override fun onCreateViewHolder(parent: ViewGroup, viewType: Int): Fila {
        val vista = ItemEmpresaBinding.inflate(LayoutInflater.from(parent.context), parent, false)
        val margenes = parent.paddingLeft + parent.paddingRight + vista.root.paddingLeft + vista.root.paddingRight
        return Fila(vista, anchoLibre = parent.width - margenes, alTocar)
    }

    override fun onBindViewHolder(holder: Fila, position: Int) = holder.mostrar(getItem(position))

    /** [anchoLibre]: lo que queda dentro de la tarjeta, sin sus márgenes. */
    class Fila(
        private val vista: ItemEmpresaBinding,
        private val anchoLibre: Int,
        private val alTocar: (Empresa) -> Unit,
    ) : RecyclerView.ViewHolder(vista.root) {

        private val contexto = vista.root.context

        fun mostrar(tarjeta: Tarjeta) {
            val empresa = tarjeta.empresa
            vista.nombre.text = empresa.nombre
            vista.tipo.text = contexto.tipoYUnidad(empresa)
            mostrarIniciales(tarjeta)

            // Sin proyección no hay nada que ver: no se abre.
            val seAbre = empresa.tieneProyeccion
            vista.root.setBackgroundResource(if (seAbre) R.drawable.fondo_empresa else R.drawable.fondo_sin_proyeccion)
            vista.root.setOnClickListener { alTocar(empresa) }
            vista.root.isClickable = seAbre
            vista.abrir.isVisible = seAbre
            vista.sinProyeccion.isVisible = !seAbre

            vista.linea.isVisible = tarjeta.resumen != null
            vista.montos.isVisible = tarjeta.resumen != null
            if (tarjeta.resumen != null) mostrarMontos(tarjeta.resumen, empresa.moneda)
        }

        private fun mostrarIniciales(tarjeta: Tarjeta) {
            val (fondo, letra) = when {
                !tarjeta.empresa.tieneProyeccion -> R.color.sin_proyeccion_fondo to R.color.texto_ayuda
                tarjeta.amarilla -> R.color.amarillo to R.color.grafito
                else -> R.color.grafito to R.color.amarillo
            }
            vista.iniciales.text = iniciales(tarjeta.empresa.nombre)
            vista.iniciales.backgroundTintList = contexto.getColorStateList(fondo)
            vista.iniciales.setTextColor(contexto.getColor(letra))
        }

        private fun mostrarMontos(resumen: Resumen, moneda: String) {
            val total = resumen.totales.ventasNetas
            vista.frase.mostrar(seEsperaVender(resumen.periodos.map { it.etiqueta }))
            vista.total.text = totalConMoneda(total, moneda)

            val ultima = ultimaLinea(resumen)
            val (flecha, color) = when (ultima?.sube) {
                true -> R.drawable.ic_sube to R.color.exito
                false -> R.drawable.ic_baja to R.color.error
                null -> 0 to R.color.texto_ayuda
            }
            vista.crecimiento.mostrar(ultima?.texto)
            vista.crecimiento.setTextColor(contexto.getColor(color))
            vista.crecimiento.setCompoundDrawablesRelativeWithIntrinsicBounds(flecha, 0, 0, 0)
            TextViewCompat.setCompoundDrawableTintList(vista.crecimiento, contexto.getColorStateList(color))

            vista.barras.isVisible = total != null
            vista.barras.mostrar(resumen.periodos.map { Barra(it.ventasNetas, etiquetaCorta(it.etiqueta)) })
            acomodarBarras()
        }

        /** "12 345,60 USD", con la moneda en letra más chica. */
        private fun totalConMoneda(total: BigDecimal?, moneda: String) = SpannableString(conMoneda(total, moneda)).apply {
            setSpan(RelativeSizeSpan(PARTE_MONEDA), monto(total).length, length, Spanned.SPAN_INCLUSIVE_EXCLUSIVE)
        }

        /** Las barras van al lado del total si entran; si no, debajo y a todo lo ancho. */
        private fun acomodarBarras() {
            val separacion = vista.montos.dividerDrawable.intrinsicWidth
            val alLado = anchoCompleto(vista.total) + separacion + vista.barras.anchoCompleto <= anchoLibre
            vista.montos.orientation = if (alLado) LinearLayout.HORIZONTAL else LinearLayout.VERTICAL
            vista.textos.updateLayoutParams { width = if (alLado) 0 else MATCH_PARENT }
            vista.barras.updateLayoutParams { width = if (alLado) WRAP_CONTENT else MATCH_PARENT }
        }

        /** Lo que ocupa el texto con su letra más grande: la vista la achica sola si no entra. */
        private fun anchoCompleto(texto: TextView): Float {
            val letra = TextPaint(texto.paint).apply { textSize = texto.autoSizeMaxTextSize.toFloat() }
            return Layout.getDesiredWidth(texto.text, letra)
        }
    }

    private object Diferencias : DiffUtil.ItemCallback<Tarjeta>() {
        override fun areItemsTheSame(oldItem: Tarjeta, newItem: Tarjeta) = oldItem.empresa.id == newItem.empresa.id
        override fun areContentsTheSame(oldItem: Tarjeta, newItem: Tarjeta) = oldItem == newItem
    }

    private companion object {
        /** En la maqueta, el total mide 25 y la moneda, 14. */
        const val PARTE_MONEDA = 0.56f
    }
}
