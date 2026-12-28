package predicont.espoch.datos.local

import predicont.espoch.datos.remoto.Tokens

/** Dónde queda guardada la sesión. La app usa [SesionCifrada]; las pruebas de la PC, la memoria. */
interface AlmacenSesion {

    /** Los tokens guardados, o `null` si no hay o si no se pueden leer. */
    fun leer(): Tokens?

    fun guardar(tokens: Tokens)

    fun borrar()
}
