package predicont.espoch.pantallas.comun

import android.content.Context
import androidx.annotation.ColorInt
import predicont.espoch.R

/**
 * El color de una categoría, según su lugar en `categorias` de `/datos/`, desde 0. Así cada una tiene
 * el mismo en todas las pestañas. Desde la sexta van juntas, con el de "Otras".
 */
@ColorInt
fun Context.colorCategoria(posicion: Int): Int =
    resources.getIntArray(R.array.colores_categorias).getOrElse(posicion) { getColor(R.color.categoria_otras) }
