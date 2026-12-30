package predicont.espoch.datos

import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test
import predicont.espoch.Caso
import predicont.espoch.Casos
import predicont.espoch.datos.local.AlmacenDatosEnMemoria

class UltimosDatosTest {

    private val almacen = AlmacenDatosEnMemoria()
    private var hora = 1_000L
    private val ultimos = abrir()

    /** Otro objeto, como cuando se cierra la app y se vuelve a abrir: solo queda lo que está en el almacén. */
    private fun abrir() = UltimosDatos(almacen, reloj = { hora }, hilo = Dispatchers.Unconfined)

    private fun completos(caso: Caso) = DatosCompletos(caso.resumen, caso.presupuesto, caso.datos, caso.proyeccion)

    @Test
    fun `sin nada guardado no hay datos`() = runTest {
        assertNull(ultimos.empresas())
        assertNull(ultimos.resumen(1))
        assertNull(ultimos.completos(1))
    }

    @Test
    fun `todo se lee igual a como llego, tambien con datos que faltan`() = runTest {
        val casos = listOf(Casos.caso1, Casos.caso2, Casos.caso1SinPrecio, Casos.caso1ConJunio, Casos.sinReparto)
        ultimos.guardarEmpresas(Casos.empresas, ultimos.turno)
        casos.forEachIndexed { i, caso -> ultimos.guardarCompletos(i.toLong(), completos(caso), ultimos.turno) }

        val otraVez = abrir()

        assertEquals(Fechado(Casos.empresas, 1_000), otraVez.empresas())
        casos.forEachIndexed { i, caso ->
            assertEquals(Fechado(completos(caso), 1_000), otraVez.completos(i.toLong()))
        }
    }

    @Test
    fun `cada dato lleva la hora en que llego`() = runTest {
        ultimos.guardarEmpresas(Casos.empresas, ultimos.turno)
        hora = 2_000
        ultimos.guardarResumen(1, Casos.caso1.resumen, ultimos.turno)

        assertEquals(1_000L, abrir().empresas()?.fecha)
        assertEquals(Fechado(Casos.caso1.resumen, 2_000), abrir().resumen(1))
    }

    @Test
    fun `las cuatro respuestas de una empresa actualizan el resumen de su tarjeta`() = runTest {
        ultimos.guardarResumen(1, Casos.caso2.resumen, ultimos.turno)
        hora = 2_000

        ultimos.guardarCompletos(1, completos(Casos.caso1), ultimos.turno)

        assertEquals(Fechado(Casos.caso1.resumen, 2_000), abrir().resumen(1))
    }

    @Test
    fun `olvidar una empresa no borra las demas`() = runTest {
        for (id in 1L..2L) ultimos.guardarCompletos(id, completos(Casos.caso1), ultimos.turno)

        ultimos.olvidar(1, ultimos.turno)

        for (datos in listOf(ultimos, abrir())) {
            assertNull(datos.resumen(1))
            assertNull(datos.completos(1))
            assertEquals(completos(Casos.caso1), datos.completos(2)?.datos)
        }
    }

    @Test
    fun `se olvida la empresa que sale de la lista o se queda sin proyeccion`() = runTest {
        val (primera, segunda) = Casos.empresas
        ultimos.guardarEmpresas(Casos.empresas, ultimos.turno)
        for (empresa in listOf(primera, segunda)) {
            ultimos.guardarCompletos(empresa.id, completos(Casos.caso1), ultimos.turno)
        }

        // La primera ya no está.
        ultimos.guardarEmpresas(listOf(segunda), ultimos.turno)
        assertNull(ultimos.completos(primera.id))
        assertEquals(completos(Casos.caso1), ultimos.completos(segunda.id)?.datos)

        ultimos.guardarEmpresas(listOf(segunda.copy(tieneProyeccion = false)), ultimos.turno)
        assertNull(ultimos.completos(segunda.id))
        assertNull(ultimos.resumen(segunda.id))
        assertEquals(setOf("empresas"), almacen.guardados.keys)
    }

    @Test
    fun `borrar todo no deja nada, ni en la memoria ni en el telefono`() = runTest {
        ultimos.guardarEmpresas(Casos.empresas, ultimos.turno)
        ultimos.guardarCompletos(1, completos(Casos.caso1), ultimos.turno)

        ultimos.borrarTodo()

        assertEquals(emptyMap<String, String>(), almacen.guardados)
        assertNull(ultimos.empresas())
        assertNull(ultimos.resumen(1))
        assertNull(ultimos.completos(1))
    }

    @Test
    fun `lo que se pidio antes de cerrar la sesion ya no se guarda`() = runTest {
        val turno = ultimos.turno
        ultimos.borrarTodo()

        ultimos.guardarEmpresas(Casos.empresas, turno)
        ultimos.guardarResumen(1, Casos.caso1.resumen, turno)
        ultimos.guardarCompletos(1, completos(Casos.caso1), turno)

        assertEquals(emptyMap<String, String>(), almacen.guardados)
        assertNull(ultimos.empresas())
        assertNull(ultimos.resumen(1))
        assertNull(ultimos.completos(1))
    }

    @Test
    fun `lo que pidio una persona no cambia lo de la siguiente`() = runTest {
        val turno = ultimos.turno
        ultimos.borrarTodo()
        ultimos.guardarCompletos(1, completos(Casos.caso2), ultimos.turno)

        ultimos.guardarCompletos(1, completos(Casos.caso1), turno)
        ultimos.olvidar(1, turno)

        assertEquals(completos(Casos.caso2), ultimos.completos(1)?.datos)
        assertEquals(completos(Casos.caso2), abrir().completos(1)?.datos)
    }

    @Test
    fun `un dato que no se entiende es como si no hubiera`() = runTest {
        ultimos.guardarCompletos(1, completos(Casos.caso1), ultimos.turno)
        for (danado in listOf("", "no es json", "{}", "[]", """{"datos": {"resumen": null}, "fecha": 1}""")) {
            for (nombre in listOf("empresas", "resumen_1", "completos_1")) almacen.guardados[nombre] = danado

            val otraVez = abrir()

            assertNull(otraVez.empresas())
            assertNull(otraVez.resumen(1))
            assertNull(otraVez.completos(1))
        }
    }

    @Test
    fun `si el telefono no puede guardar quedan en la memoria mientras la app este abierta`() = runTest {
        almacen.puedeGuardar = false

        ultimos.guardarCompletos(1, completos(Casos.caso1), ultimos.turno)

        assertEquals(completos(Casos.caso1), ultimos.completos(1)?.datos)
        assertNull(abrir().completos(1))
    }
}
