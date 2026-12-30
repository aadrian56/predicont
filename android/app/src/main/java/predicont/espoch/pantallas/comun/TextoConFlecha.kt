package predicont.espoch.pantallas.comun

import android.widget.TextView
import androidx.annotation.ColorRes
import androidx.appcompat.content.res.AppCompatResources
import androidx.core.widget.TextViewCompat
import kotlin.math.roundToInt
import predicont.espoch.R

/** Cuánto cambian las ventas. [sube]: `true` si crecen y `false` si bajan; en los demás casos no lleva flecha. */
data class TextoConFlecha(val texto: Texto, val sube: Boolean? = null)

/** Los dos lugares donde se lee. Sobre el panel oscuro, los colores son más claros para que se distingan. */
enum class EstiloFlecha(
    @param:ColorRes val sube: Int,
    @param:ColorRes val baja: Int,
    @param:ColorRes val sinFlecha: Int,
    /** Lo que mide la flecha, en dp. */
    val lado: Int,
) {
    TARJETA(R.color.exito, R.color.error, R.color.texto_ayuda, lado = 16),
    PANEL(R.color.sube_sobre_grafito, R.color.baja_sobre_grafito, R.color.texto_sobre_grafito, lado = 20),
}

/** Escribe la línea con su flecha y su color. Si no hay, oculta la vista. */
fun TextView.mostrar(linea: TextoConFlecha?, estilo: EstiloFlecha) {
    val (dibujo, color) = when (linea?.sube) {
        true -> R.drawable.ic_sube to estilo.sube
        false -> R.drawable.ic_baja to estilo.baja
        null -> null to estilo.sinFlecha
    }
    val lado = (estilo.lado * resources.displayMetrics.density).roundToInt()
    val flecha = dibujo?.let { AppCompatResources.getDrawable(context, it) }?.apply { setBounds(0, 0, lado, lado) }

    mostrar(linea?.texto)
    setTextColor(context.getColor(color))
    setCompoundDrawablesRelative(flecha, null, null, null)
    TextViewCompat.setCompoundDrawableTintList(this, context.getColorStateList(color))
}
