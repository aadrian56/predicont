package predicont.espoch

import java.io.File
import javax.xml.parsers.DocumentBuilderFactory
import org.w3c.dom.Element
import predicont.espoch.pantallas.comun.Texto

/**
 * Escribe un [Texto] tal como se lee en la pantalla, para comparar frases completas. Los textos se leen de los
 * archivos de la app porque el orden de sus datos está ahí.
 */
object Textos {

    private val textos: Map<Int, String> by lazy {
        val archivos = File("src/main/res/values").listFiles { archivo -> archivo.name.startsWith("textos_") }
        checkNotNull(archivos) { "No se encontraron los textos de la app" }.flatMap(::leerArchivo).toMap()
    }

    private fun leerArchivo(archivo: File): List<Pair<Int, String>> {
        val nodos = DocumentBuilderFactory.newInstance().newDocumentBuilder().parse(archivo)
            .getElementsByTagName("string")
        return (0 until nodos.length).map { nodos.item(it) as Element }
            .map { R.string::class.java.getField(it.getAttribute("name")).getInt(null) to it.textContent }
    }

    /** El espacio de los números es especial, porque no deja partirlos. Aquí sale como uno normal. */
    fun leer(texto: Texto): String = when (texto) {
        is Texto.Propio -> textos.getValue(texto.id).format(*texto.datos.toTypedArray())
        is Texto.DeLaApi -> texto.valor
    }.replace('\u00A0', ' ')
}
