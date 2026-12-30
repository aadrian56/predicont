package predicont.espoch.datos.local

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

/** Trabaja con otra carpeta y otra clave, para no borrar los datos que haya en el teléfono. */
@RunWith(AndroidJUnit4::class)
class DatosCifradosTest {

    private val contexto = InstrumentationRegistry.getInstrumentation().targetContext
    private val carpeta = File(contexto.noBackupFilesDir, NOMBRE)
    private val claves = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
    private val datos = DatosCifrados(contexto, NOMBRE)

    @After
    fun limpiar() {
        carpeta.deleteRecursively()
        claves.deleteEntry(CLAVE)
    }

    /** Otro objeto, como cuando se cierra la app y se vuelve a abrir. */
    private fun abrirDeNuevo() = DatosCifrados(contexto, NOMBRE)

    @Test
    fun loGuardadoSeLeeIgual() {
        assertNull(datos.leer("empresas"))

        datos.guardar("empresas", "Panadería Ñusta")
        datos.guardar("resumen_1", "otro dato")
        datos.guardar("resumen_1", "lo más nuevo")

        assertEquals("Panadería Ñusta", abrirDeNuevo().leer("empresas"))
        assertEquals("lo más nuevo", abrirDeNuevo().leer("resumen_1"))
    }

    @Test
    fun unDatoMuyLargoSeLeeIgual() {
        val largo = "0123456789".repeat(50_000)

        datos.guardar("completos_1", largo)

        assertEquals(largo, abrirDeNuevo().leer("completos_1"))
    }

    @Test
    fun noQuedaEnTextoPlano() {
        datos.guardar("empresas", "Panadería")

        val archivos = checkNotNull(carpeta.listFiles())
        assertEquals(listOf("empresas"), archivos.map { it.name })
        assertFalse(archivos.single().readBytes().decodeToString().contains("Panader"))
    }

    @Test
    fun cadaVezSeCifraDistinto() {
        datos.guardar("empresas", "igual")
        val primero = File(carpeta, "empresas").readBytes().toList()

        datos.guardar("empresas", "igual")

        assertNotEquals(primero, File(carpeta, "empresas").readBytes().toList())
    }

    @Test
    fun siElArchivoEstaDanadoNoHayDatoYSePuedeGuardarOtraVez() {
        for (danado in listOf(ByteArray(0), ByteArray(5), ByteArray(100))) {
            datos.guardar("empresas", "dato")
            File(carpeta, "empresas").writeBytes(danado)

            assertNull(abrirDeNuevo().leer("empresas"))
            assertFalse(File(carpeta, "empresas").exists())
        }
        datos.guardar("empresas", "dato")
        assertEquals("dato", abrirDeNuevo().leer("empresas"))
    }

    @Test
    fun siSePierdeLaClaveNoHayDato() {
        datos.guardar("empresas", "dato")
        claves.deleteEntry(CLAVE)

        assertNull(abrirDeNuevo().leer("empresas"))
    }

    @Test
    fun alBorrarUnoQuedanLosDemas() {
        datos.guardar("resumen_1", "uno")
        datos.guardar("resumen_2", "dos")

        datos.borrar("resumen_1")

        assertNull(datos.leer("resumen_1"))
        assertEquals("dos", datos.leer("resumen_2"))
    }

    @Test
    fun alBorrarTodoNoQuedanArchivosNiClave() {
        datos.guardar("empresas", "uno")
        datos.guardar("completos_1", "dos")
        assertTrue(claves.containsAlias(CLAVE))

        datos.borrarTodo()

        assertFalse(carpeta.exists())
        assertFalse(claves.containsAlias(CLAVE))
        assertNull(datos.leer("empresas"))
        datos.guardar("empresas", "otra persona")
        assertEquals("otra persona", abrirDeNuevo().leer("empresas"))
    }

    private companion object {
        const val NOMBRE = "datos_de_prueba"
        const val CLAVE = "predicont_$NOMBRE"
    }
}
