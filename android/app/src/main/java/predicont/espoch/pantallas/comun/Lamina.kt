package predicont.espoch.pantallas.comun

import androidx.annotation.DrawableRes
import androidx.annotation.StringRes

/** Lo que muestra cada lámina de [LaminasView]. */
class Lamina(
    @param:DrawableRes val dibujo: Int,
    @param:StringRes val titulo: Int,
    @param:StringRes val texto: Int,
)
