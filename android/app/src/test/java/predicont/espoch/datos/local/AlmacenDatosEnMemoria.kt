package predicont.espoch.datos.local

/** Reemplaza a DatosCifrados en las pruebas de la PC, donde no existe Android Keystore. */
class AlmacenDatosEnMemoria : AlmacenDatos {

    val guardados = mutableMapOf<String, String>()

    /** Como un teléfono sin espacio o que no puede cifrar. */
    var puedeGuardar = true

    override fun leer(nombre: String): String? = guardados[nombre]

    override fun guardar(nombre: String, texto: String) {
        if (puedeGuardar) guardados[nombre] = texto
    }

    override fun borrar(nombre: String) {
        guardados -= nombre
    }

    override fun borrarTodo() = guardados.clear()
}
