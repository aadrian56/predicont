package predicont.espoch

import predicont.espoch.datos.remoto.DatosEmpresa
import predicont.espoch.datos.remoto.Empresa
import predicont.espoch.datos.remoto.Presupuesto
import predicont.espoch.datos.remoto.Proyeccion
import predicont.espoch.datos.remoto.Resumen
import predicont.espoch.datos.remoto.formatoJson

/**
 * Las respuestas de la API con los casos del PLAN, copiadas tal cual en resources/casos. Son para
 * las pruebas de todas las pantallas.
 */
object Casos {

    /** Los Casos 1 y 2, y una tercera empresa sin proyección. */
    val empresas: List<Empresa> by lazy { leer("empresas") }

    val caso1 = Caso("caso1")
    val caso2 = Caso("caso2")

    /** CP-20: el Caso 1 sin el precio de Niños. */
    val caso1SinPrecio = Caso("caso1_sin_precio")

    /** Un archivo como texto, para que lo entregue un servidor simulado. */
    fun texto(archivo: String): String =
        checkNotNull(javaClass.getResource("/casos/$archivo.json")) { "No existe casos/$archivo.json" }.readText()

    inline fun <reified T> leer(archivo: String): T = formatoJson.decodeFromString(texto(archivo))
}

class Caso(val carpeta: String) {
    val resumen: Resumen by lazy { Casos.leer("$carpeta/resumen") }
    val presupuesto: Presupuesto by lazy { Casos.leer("$carpeta/presupuesto") }
    val datos: DatosEmpresa by lazy { Casos.leer("$carpeta/datos") }
    val proyeccion: Proyeccion by lazy { Casos.leer("$carpeta/proyeccion") }
}
