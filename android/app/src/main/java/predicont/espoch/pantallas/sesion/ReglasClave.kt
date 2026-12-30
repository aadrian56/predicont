package predicont.espoch.pantallas.sesion

/** Lo que se comprueba mientras se escribe la contraseña nueva. Lo demás lo revisa la API. */
enum class ReglaClave { LARGO, NO_SOLO_NUMEROS, IGUALES }

private const val LARGO_MINIMO = 8

/**
 * Las reglas que ya se cumplen. Sin escribir nada, ninguna. El largo se cuenta como en Django: un
 * emoji es un carácter, aunque para Kotlin ocupe dos.
 */
fun reglas(nueva: String, repetida: String): Set<ReglaClave> = buildSet {
    if (nueva.codePointCount(0, nueva.length) >= LARGO_MINIMO) add(ReglaClave.LARGO)
    if (nueva.any { !it.isDigit() }) add(ReglaClave.NO_SOLO_NUMEROS)
    if (nueva.isNotEmpty() && nueva == repetida) add(ReglaClave.IGUALES)
}
