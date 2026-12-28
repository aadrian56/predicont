package predicont.espoch.datos.local

import predicont.espoch.datos.remoto.Tokens

/** Reemplaza a SesionCifrada en las pruebas de la PC, donde no existe Android Keystore. */
class AlmacenEnMemoria(var guardado: Tokens? = null) : AlmacenSesion {

    override fun leer() = guardado

    override fun guardar(tokens: Tokens) {
        guardado = tokens
    }

    override fun borrar() {
        guardado = null
    }
}
