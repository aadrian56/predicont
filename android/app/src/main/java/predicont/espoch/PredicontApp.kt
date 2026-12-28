package predicont.espoch

import android.app.Application

/** Se crea una sola vez, al abrir la app, y guarda lo que comparten todas las pantallas. */
class PredicontApp : Application() {
    val contenedor by lazy { Contenedor(this) }
}
