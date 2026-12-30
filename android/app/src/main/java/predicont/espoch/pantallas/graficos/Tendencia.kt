package predicont.espoch.pantallas.graficos

import kotlin.math.abs
import predicont.espoch.R
import predicont.espoch.datos.remoto.DatosEmpresa
import predicont.espoch.datos.remoto.Presupuesto
import predicont.espoch.pantallas.comun.Diferencia
import predicont.espoch.pantallas.comun.Texto
import predicont.espoch.pantallas.comun.diferencia
import predicont.espoch.pantallas.comun.etiquetaCorta
import predicont.espoch.pantallas.comun.etiquetaEnFrase
import predicont.espoch.pantallas.comun.unidadesDe
import predicont.espoch.pantallas.comun.yaVendidos

// Qué se dibuja y qué se lee en la tendencia. Son funciones puras: el dibujo lo hace TendenciaView.

/** Un periodo del gráfico. Sin [unidades], no hay ventas registradas de lo elegido. */
data class Punto(val numero: Int, val etiqueta: String, val unidades: Long?)

data class Tendencia(
    val vendidos: List<Punto>,
    val porVender: List<Punto>,
    val elegido: Punto,
    /** Con el último periodo vendido. Solo la lleva un periodo por vender. */
    val diferencia: Diferencia?,
) {
    val puntos: List<Punto> get() = vendidos + porVender

    /** Un periodo sin dato se salta. */
    val lineaVendida: List<Punto> get() = vendidos.filter { it.unidades != null }

    /** Sale del último vendido, para que las dos líneas se toquen. */
    val lineaPorVender: List<Punto> get() = lineaVendida.takeLast(1) + porVender.filter { it.unidades != null }

    /** "Se esperan vender en marzo." o "Se vendieron en marzo.", debajo de las unidades. */
    val frase: Texto
        get() {
            val id = when {
                elegido in porVender -> R.string.graficos_se_esperan
                elegido.unidades != null -> R.string.graficos_se_vendieron
                else -> R.string.graficos_sin_ventas
            }
            return Texto.Propio(id, listOf(etiquetaEnFrase(elegido.etiqueta)))
        }
}

/** La tendencia de lo elegido, que ya debe estar vigente. */
fun tendencia(datos: DatosEmpresa, presupuesto: Presupuesto, seleccion: Seleccion): Tendencia {
    val (categoria, producto, periodo) = seleccion
    val vendidos = yaVendidos(datos, presupuesto)
        .map { Punto(it.numero, it.etiqueta, it.unidadesDe(categoria, producto)) }
    val porVender = presupuesto.periodos
        .map { Punto(it.numero, it.etiqueta, it.unidadesDe(categoria, producto)) }

    val elegido = (vendidos + porVender).find { it.numero == periodo } ?: porVender.first()
    val ultimo = vendidos.lastOrNull()
    val diferencia = ultimo
        ?.takeIf { elegido in porVender }
        ?.let { diferencia(elegido.unidades, it.unidades, it.etiqueta) }

    return Tendencia(vendidos, porVender, elegido, diferencia)
}

/** El título de la tendencia, con el nombre de lo elegido. */
fun pregunta(datos: DatosEmpresa, seleccion: Seleccion): Texto {
    val nombre = seleccion.nombre(datos) ?: return Texto.Propio(R.string.graficos_cuanto_todo)
    return Texto.Propio(R.string.graficos_cuanto_de, listOf(nombre))
}

/**
 * Por qué lo elegido no tiene reparto, o `null` si lo tiene. Si le falta a toda la empresa, el motivo lo dice
 * la API; si no, es una categoría o un producto que se agregó después de proyectar.
 */
fun motivoSinReparto(presupuesto: Presupuesto, seleccion: Seleccion): Texto? {
    val (categoria, producto) = seleccion
    val sinLineas = presupuesto.periodos.all { it.lineas.isEmpty() }
    return when {
        sinLineas && presupuesto.mensaje != null -> Texto.DeLaApi(presupuesto.mensaje)
        presupuesto.periodos.any { it.unidadesDe(categoria, producto) != null } -> null
        else -> Texto.Propio(R.string.graficos_sin_proyectar)
    }
}

/** Cuánto puede haber entre dos marcas del eje de unidades: esto, o esto por 10, por 100... */
private val DISTANCIAS = listOf(10L, 15L, 20L, 25L, 30L, 40L, 50L, 75L)

/** Cuatro marcas redondas para el eje de unidades: 0 y otras tres, hasta alcanzar a [mayor]. */
fun marcas(mayor: Long): List<Long> {
    // Con pocas unidades van de 1 en 1 hasta de 5 en 5, porque no hay medias unidades.
    val grandes = generateSequence(1L) { it * 10 }.flatMap { por -> DISTANCIAS.map { it * por } }
    val distancia = ((1L..5L).asSequence() + grandes).first { it * 3 >= mayor }
    return List(4) { it * distancia }
}

/** Un nombre más largo se corta en el eje, igual que en la web. */
private const val LETRAS_NOMBRE = 16

/** El nombre de un periodo debajo del gráfico. */
fun nombreEnEje(etiqueta: String): String {
    val nombre = etiquetaCorta(etiqueta)
    return if (nombre.length <= LETRAS_NOMBRE) nombre else "${nombre.take(LETRAS_NOMBRE - 1).trimEnd()}…"
}

/** El espacio que ocupa un nombre a lo ancho del gráfico. */
data class Lugar(val desde: Float, val hasta: Float)

/** El lugar de un nombre: centrado debajo de su periodo o, si ahí se sale de [dentro], lo más cerca que entre. */
fun ubicar(centro: Float, ancho: Float, dentro: Lugar): Lugar {
    val desde = (centro - ancho / 2).coerceAtMost(dentro.hasta - ancho).coerceAtLeast(dentro.desde)
    return Lugar(desde, desde + ancho)
}

/**
 * Qué nombres se ven, según su posición en [lugares]: uno cada tantos, contando desde el último, para que
 * ninguno se monte sobre otro. El del elegido va aparte, en un recuadro: los que chocan con él no salen.
 */
fun nombresQueSeVen(lugares: List<Lugar>, recuadro: Lugar, entreNombres: Float, alRecuadro: Float): List<Int> {
    fun unoCada(cuantos: Int) = lugares.indices.reversed().step(cuantos).toList()

    val cuantos = lugares.indices.map { it + 1 }.first { cuantos ->
        unoCada(cuantos).zipWithNext().all { (derecha, izquierda) ->
            lugares[izquierda].hasta + entreNombres <= lugares[derecha].desde
        }
    }
    return unoCada(cuantos).filter {
        lugares[it].hasta + alRecuadro <= recuadro.desde || recuadro.hasta + alRecuadro <= lugares[it].desde
    }
}

/** El periodo que está debajo del dedo. Solo cuenta la distancia de lado, no la altura. */
fun masCercano(lugar: Float, numeros: List<Int>): Int = numeros.minBy { abs(it - lugar) }
