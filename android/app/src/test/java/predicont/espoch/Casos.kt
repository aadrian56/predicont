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

    /** CP-34: el Caso 1 con junio registrado después de proyectar. */
    val caso1ConJunio = Caso("caso1_con_junio")

    /** CP-17: una empresa sin ventas. Tiene proyección, pero no reparto. */
    val sinReparto = Caso("sin_reparto")

    /** CP-06: R² de 0,8705 (Media) y de 0,5814 (Baja). Solo tienen la proyección. */
    val confiabilidadMedia = Caso("confiabilidad_media")
    val confiabilidadBaja = Caso("confiabilidad_baja")

    /** CP-14: vende siempre lo mismo, y por eso no tiene R². Solo tiene la proyección. */
    val ventasConstantes = Caso("ventas_constantes")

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

    /** El id de una categoría, o el de un producto con el de su categoría. Con "Todo", ninguno. */
    fun buscar(nombre: String): Pair<Long?, Long?> {
        if (nombre == "Todo") return null to null
        for (categoria in datos.categorias) {
            if (categoria.nombre == nombre) return categoria.id to null
            val producto = categoria.productos.find { it.nombre == nombre } ?: continue
            return categoria.id to producto.id
        }
        error("No existe $nombre en $carpeta")
    }
}
