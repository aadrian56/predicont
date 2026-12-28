package predicont.espoch.datos.local

import android.content.Context
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.Base64
import androidx.core.content.edit
import java.security.KeyStore
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec
import predicont.espoch.datos.remoto.Tokens
import predicont.espoch.datos.remoto.formatoJson

/**
 * Guarda los tokens cifrados con AES-GCM. La clave se crea dentro de Android Keystore, el almacén
 * seguro del teléfono, y no sale de ahí: la app solo le pide cifrar y descifrar.
 */
class SesionCifrada(contexto: Context, nombre: String = "sesion") : AlmacenSesion {

    private val archivo = contexto.getSharedPreferences(nombre, Context.MODE_PRIVATE)
    private val nombreClave = "predicont_$nombre"

    override fun leer(): Tokens? {
        val guardado = archivo.getString(DATO, null) ?: return null
        return try {
            formatoJson.decodeFromString<Tokens>(descifrar(guardado))
        } catch (error: Exception) {
            // El archivo está dañado o la clave ya no sirve. Da igual cuál: se pide iniciar sesión.
            empezarDeNuevo()
            null
        }
    }

    /** Si el teléfono no puede cifrar, no guarda nada: la sesión dura hasta que se cierre la app. */
    override fun guardar(tokens: Tokens) {
        try {
            val cifrado = cifrar(formatoJson.encodeToString(tokens))
            archivo.edit { putString(DATO, cifrado) }
        } catch (error: Exception) {
            empezarDeNuevo()
        }
    }

    /** Espera a que se borre del teléfono, por si la app se cierra justo después de "Salir". */
    override fun borrar() = archivo.edit(commit = true) { clear() }

    /** Quita también la clave, para crear otra la próxima vez. */
    private fun empezarDeNuevo() {
        borrar()
        runCatching { almacenSeguro().deleteEntry(nombreClave) }
    }

    /** El resultado lleva primero el vector inicial, distinto cada vez, y después el texto cifrado. */
    private fun cifrar(texto: String): String {
        val cifrador = Cipher.getInstance(METODO)
        cifrador.init(Cipher.ENCRYPT_MODE, clave())
        return Base64.encodeToString(cifrador.iv + cifrador.doFinal(texto.encodeToByteArray()), Base64.NO_WRAP)
    }

    private fun descifrar(guardado: String): String {
        val datos = Base64.decode(guardado, Base64.NO_WRAP)
        val cifrador = Cipher.getInstance(METODO)
        cifrador.init(Cipher.DECRYPT_MODE, clave(), GCMParameterSpec(BITS_SELLO, datos, 0, BYTES_VECTOR))
        return cifrador.doFinal(datos, BYTES_VECTOR, datos.size - BYTES_VECTOR).decodeToString()
    }

    private fun almacenSeguro(): KeyStore = KeyStore.getInstance(PROVEEDOR).apply { load(null) }

    /** La clave guardada en el teléfono; la primera vez, la crea. */
    private fun clave(): SecretKey {
        (almacenSeguro().getKey(nombreClave, null) as? SecretKey)?.let { return it }

        val usos = KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT
        val condiciones = KeyGenParameterSpec.Builder(nombreClave, usos)
            .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
            .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
            .setKeySize(256)
            .build()
        return KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, PROVEEDOR)
            .apply { init(condiciones) }
            .generateKey()
    }

    private companion object {
        const val DATO = "tokens"
        const val PROVEEDOR = "AndroidKeyStore"
        const val METODO = "AES/GCM/NoPadding"
        const val BYTES_VECTOR = 12
        const val BITS_SELLO = 128
    }
}
