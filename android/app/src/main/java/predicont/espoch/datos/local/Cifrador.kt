package predicont.espoch.datos.local

import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import java.security.KeyStore
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

/**
 * Cifra con AES-GCM. La clave se crea dentro de Android Keystore, el almacén seguro del teléfono, y no
 * sale de ahí: la app solo le pide cifrar y descifrar. Las dos funciones fallan si el teléfono no puede.
 */
class Cifrador(private val nombreClave: String) {

    /** El resultado lleva primero el vector inicial, distinto cada vez, y después el texto cifrado. */
    fun cifrar(texto: String): ByteArray {
        val cifrador = Cipher.getInstance(METODO)
        cifrador.init(Cipher.ENCRYPT_MODE, clave())
        return cifrador.iv + cifrador.doFinal(texto.encodeToByteArray())
    }

    fun descifrar(datos: ByteArray): String {
        val cifrador = Cipher.getInstance(METODO)
        cifrador.init(Cipher.DECRYPT_MODE, clave(), GCMParameterSpec(BITS_SELLO, datos, 0, BYTES_VECTOR))
        return cifrador.doFinal(datos, BYTES_VECTOR, datos.size - BYTES_VECTOR).decodeToString()
    }

    /** Sin la clave, lo que se cifró con ella ya no se puede leer. La próxima vez se crea otra. */
    fun borrarClave() {
        runCatching { almacenSeguro().deleteEntry(nombreClave) }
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
        const val PROVEEDOR = "AndroidKeyStore"
        const val METODO = "AES/GCM/NoPadding"
        const val BYTES_VECTOR = 12
        const val BITS_SELLO = 128
    }
}
