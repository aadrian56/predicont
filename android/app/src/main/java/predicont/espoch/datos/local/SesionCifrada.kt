package predicont.espoch.datos.local

import android.content.Context
import android.util.Base64
import androidx.core.content.edit
import predicont.espoch.datos.remoto.Tokens
import predicont.espoch.datos.remoto.formatoJson

/**
 * Guarda los tokens cifrados con una clave de Android Keystore (ver [Cifrador]).
 */
class SesionCifrada(contexto: Context, nombre: String = "sesion") : AlmacenSesion {

    private val archivo = contexto.getSharedPreferences(nombre, Context.MODE_PRIVATE)
    private val cifrador = Cifrador("predicont_$nombre")

    override fun leer(): Tokens? {
        val guardado = archivo.getString(DATO, null) ?: return null
        return try {
            formatoJson.decodeFromString<Tokens>(cifrador.descifrar(Base64.decode(guardado, Base64.NO_WRAP)))
        } catch (error: Exception) {
            // El archivo está dañado o la clave ya no sirve. Da igual cuál: se pide iniciar sesión.
            empezarDeNuevo()
            null
        }
    }

    /** Si el teléfono no puede cifrar, no guarda nada: la sesión dura hasta que se cierre la app. */
    override fun guardar(tokens: Tokens) {
        try {
            val cifrado = cifrador.cifrar(formatoJson.encodeToString(tokens))
            archivo.edit { putString(DATO, Base64.encodeToString(cifrado, Base64.NO_WRAP)) }
        } catch (error: Exception) {
            empezarDeNuevo()
        }
    }

    /** Espera a que se borre del teléfono, por si la app se cierra justo después de "Salir". */
    override fun borrar() = archivo.edit(commit = true) { clear() }

    /** Quita también la clave, para crear otra la próxima vez. */
    private fun empezarDeNuevo() {
        borrar()
        cifrador.borrarClave()
    }

    private companion object {
        const val DATO = "tokens"
    }
}
