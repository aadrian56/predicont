package predicont.espoch.datos.local

import android.content.Context
import android.util.AtomicFile
import androidx.core.util.writeBytes
import java.io.File
import java.io.FileNotFoundException

/**
 * Guarda cada dato en su propio archivo, cifrado con una clave de Android Keystore (ver [Cifrador]). Van en
 * la carpeta privada de la app que Android nunca copia. Con AtomicFile, si la app se cierra mientras
 * escribe, queda el dato anterior completo.
 */
class DatosCifrados(contexto: Context, nombre: String = "datos") : AlmacenDatos {

    private val carpeta = File(contexto.noBackupFilesDir, nombre)
    private val cifrador = Cifrador("predicont_$nombre")

    override fun leer(nombre: String): String? =
        try {
            cifrador.descifrar(archivo(nombre).readFully())
        } catch (error: FileNotFoundException) {
            null
        } catch (error: Exception) {
            // El archivo está dañado o la clave ya no sirve.
            borrar(nombre)
            null
        }

    /** Si el teléfono no puede cifrar o no hay espacio, no queda nada: tampoco el dato anterior. */
    override fun guardar(nombre: String, texto: String) {
        try {
            val cifrado = cifrador.cifrar(texto)
            carpeta.mkdirs()
            archivo(nombre).writeBytes(cifrado)
        } catch (error: Exception) {
            borrar(nombre)
        }
    }

    override fun borrar(nombre: String) = archivo(nombre).delete()

    /** Borra también la clave: aunque algo se recuperara del teléfono, ya no se podría leer. */
    override fun borrarTodo() {
        if (!carpeta.exists()) return
        carpeta.deleteRecursively()
        cifrador.borrarClave()
    }

    private fun archivo(nombre: String) = AtomicFile(File(carpeta, nombre))
}
