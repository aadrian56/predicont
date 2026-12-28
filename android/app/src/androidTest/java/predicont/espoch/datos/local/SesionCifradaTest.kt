package predicont.espoch.datos.local

import android.content.Context
import android.util.Base64
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import java.io.File
import java.security.KeyStore
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import predicont.espoch.datos.remoto.Tokens

/**
 * El cifrado usa Android Keystore, que no existe en la PC. Trabaja con otro archivo y otra clave,
 * para no cerrar la sesión que haya en el teléfono.
 */
@RunWith(AndroidJUnit4::class)
class SesionCifradaTest {

    private val contexto = InstrumentationRegistry.getInstrumentation().targetContext
    private val archivo = contexto.getSharedPreferences(NOMBRE, Context.MODE_PRIVATE)
    private val claves = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
    private val sesion = SesionCifrada(contexto, NOMBRE)
    private val tokens = Tokens("acceso-de-prueba", "renovacion-de-prueba")

    @After
    fun limpiar() {
        contexto.deleteSharedPreferences(NOMBRE)
        claves.deleteEntry("predicont_$NOMBRE")
    }

    private fun guardado(): String = checkNotNull(archivo.getString("tokens", null))

    /** Otro objeto, como cuando se cierra la app y se vuelve a abrir. */
    private fun leerDeNuevo() = SesionCifrada(contexto, NOMBRE).leer()

    @Test
    fun loGuardadoSeLeeIgual() {
        assertNull(sesion.leer())

        sesion.guardar(tokens)

        assertEquals(tokens, leerDeNuevo())
    }

    @Test
    fun losTokensNoQuedanEnTextoPlano() {
        sesion.guardar(tokens)
        archivo.edit().commit() // Espera a que termine de escribirse en el teléfono.

        val enDisco = File(contexto.dataDir, "shared_prefs/$NOMBRE.xml").readText()
        assertTrue(enDisco.contains(guardado()))
        val sinBase64 = Base64.decode(guardado(), Base64.NO_WRAP).decodeToString()
        for (secreto in listOf("acceso-de-prueba", "renovacion-de-prueba", "access", "refresh")) {
            assertFalse(enDisco.contains(secreto))
            assertFalse(sinBase64.contains(secreto))
        }
    }

    @Test
    fun cadaVezSeCifraDistinto() {
        sesion.guardar(tokens)
        val primero = guardado()

        sesion.guardar(tokens)

        assertNotEquals(primero, guardado())
    }

    @Test
    fun siElArchivoEstaDanadoNoHaySesionYSePuedeEntrarOtraVez() {
        sesion.guardar(tokens)
        archivo.edit().putString("tokens", "esto no es una sesión").commit()

        assertNull(leerDeNuevo())
        assertFalse(archivo.contains("tokens"))

        sesion.guardar(tokens)
        assertEquals(tokens, leerDeNuevo())
    }

    @Test
    fun siSePierdeLaClaveNoHaySesion() {
        sesion.guardar(tokens)
        claves.deleteEntry("predicont_$NOMBRE")

        assertNull(leerDeNuevo())
    }

    @Test
    fun alBorrarNoQuedaNada() {
        sesion.guardar(tokens)

        sesion.borrar()

        assertNull(leerDeNuevo())
        assertTrue(archivo.all.isEmpty())
    }

    private companion object {
        const val NOMBRE = "sesion_prueba"
    }
}
