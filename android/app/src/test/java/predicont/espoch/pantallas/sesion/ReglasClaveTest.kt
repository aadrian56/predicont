package predicont.espoch.pantallas.sesion

import org.junit.Assert.assertEquals
import org.junit.Test
import predicont.espoch.pantallas.sesion.ReglaClave.IGUALES
import predicont.espoch.pantallas.sesion.ReglaClave.LARGO
import predicont.espoch.pantallas.sesion.ReglaClave.NO_SOLO_NUMEROS

class ReglasClaveTest {

    private fun comprobar(nueva: String, repetida: String, vararg cumplidas: ReglaClave) =
        assertEquals("\"$nueva\" y \"$repetida\"", cumplidas.toSet(), reglas(nueva, repetida))

    @Test
    fun `sin escribir nada no se cumple ninguna`() = comprobar("", "")

    @Test
    fun `con 7 caracteres falta uno y con 8 ya alcanza`() {
        comprobar("abcdef7", "", NO_SOLO_NUMEROS)
        comprobar("abcdefg8", "", LARGO, NO_SOLO_NUMEROS)
    }

    @Test
    fun `solo con numeros no se cumple la segunda`() {
        comprobar("1234567", "")
        comprobar("12345678", "", LARGO)
        comprobar("1234567a", "", LARGO, NO_SOLO_NUMEROS)
    }

    @Test
    fun `las dos son iguales solo si estan escritas y no cambia nada`() {
        comprobar("abc", "abc", NO_SOLO_NUMEROS, IGUALES)
        comprobar("abc", "Abc", NO_SOLO_NUMEROS)
        comprobar("abc", "ab", NO_SOLO_NUMEROS)
        comprobar("", "abc")
        comprobar("12345678", "12345678", LARGO, IGUALES)
        comprobar("abcdefg8", "abcdefg8", LARGO, NO_SOLO_NUMEROS, IGUALES)
    }

    /** Django tampoco los recorta (F-R1). */
    @Test
    fun `los espacios de los extremos cuentan`() {
        comprobar(" abcdef ", " abcdef ", LARGO, NO_SOLO_NUMEROS, IGUALES)
        comprobar("abcdefg8 ", "abcdefg8", LARGO, NO_SOLO_NUMEROS)
        comprobar("1234567 ", "", LARGO, NO_SOLO_NUMEROS)
    }

    /** Para Kotlin un emoji ocupa dos lugares; para Django es un solo carácter. */
    @Test
    fun `un emoji cuenta como un caracter`() {
        comprobar("😀".repeat(4), "", NO_SOLO_NUMEROS)
        comprobar("😀".repeat(7), "", NO_SOLO_NUMEROS)
        comprobar("😀".repeat(8), "", LARGO, NO_SOLO_NUMEROS)
    }
}
