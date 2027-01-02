package predicont.espoch.datos.local

/**
 * Dónde quedan los últimos datos consultados, cada uno con su nombre. La app usa [DatosCifrados]; las
 * pruebas de la PC, la memoria. Ninguna función falla: si algo no se puede leer, es como si no estuviera.
 */
interface AlmacenDatos {

    fun leer(nombre: String): String?

    fun guardar(nombre: String, texto: String)

    fun borrar(nombre: String)

    fun borrarTodo()
}
