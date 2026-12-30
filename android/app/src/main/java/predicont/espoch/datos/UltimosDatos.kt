package predicont.espoch.datos

import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlinx.serialization.KSerializer
import kotlinx.serialization.Serializable
import kotlinx.serialization.builtins.ListSerializer
import predicont.espoch.datos.local.AlmacenDatos
import predicont.espoch.datos.remoto.DatosEmpresa
import predicont.espoch.datos.remoto.Empresa
import predicont.espoch.datos.remoto.Presupuesto
import predicont.espoch.datos.remoto.Proyeccion
import predicont.espoch.datos.remoto.Resumen
import predicont.espoch.datos.remoto.formatoJson

/** Un dato y la hora del teléfono en que llegó, en milisegundos. */
@Serializable
data class Fechado<T>(val datos: T, val fecha: Long)

/** Las cuatro respuestas de una empresa, que llegaron juntas: por eso cuadran entre sí. */
@Serializable
data class DatosCompletos(
    val resumen: Resumen,
    val presupuesto: Presupuesto,
    val datos: DatosEmpresa,
    val proyeccion: Proyeccion,
)

/**
 * Lo último que se consultó, para mostrarlo sin conexión. Se borra al cerrar la sesión.
 *
 * Una respuesta puede llegar después de cerrarla. Por eso cada consulta recuerda el [turno] en que
 * empezó: si al llegar ya es otro, no se guarda.
 */
class UltimosDatos(
    private val almacen: AlmacenDatos,
    private val reloj: () -> Long = System::currentTimeMillis,
    private val hilo: CoroutineDispatcher = Dispatchers.IO,
) {
    /** Lo que ya se leyó o se guardó. Si el teléfono no puede guardar, la app sigue teniendo esto. */
    private val memoria = mutableMapOf<String, Fechado<*>>()

    /** Cambia cada vez que se borra todo. */
    @get:Synchronized
    var turno = 0
        private set

    suspend fun empresas(): Fechado<List<Empresa>>? = leer(EMPRESAS, LISTA)

    suspend fun resumen(id: Long): Fechado<Resumen>? = leer("resumen_$id", Resumen.serializer())

    suspend fun completos(id: Long): Fechado<DatosCompletos>? = leer("completos_$id", DatosCompletos.serializer())

    /** Olvida también las empresas que salieron de la lista o que ya no tienen proyección. */
    suspend fun guardarEmpresas(empresas: List<Empresa>, turno: Int) = enTurno(turno) {
        val anteriores = buscar(EMPRESAS, LISTA)?.datos.orEmpty().map { it.id }
        val quedan = empresas.filter { it.tieneProyeccion }.map { it.id }
        (anteriores - quedan.toSet()).forEach(::quitar)
        poner(EMPRESAS, LISTA, Fechado(empresas, reloj()))
    }

    suspend fun guardarResumen(id: Long, resumen: Resumen, turno: Int) = enTurno(turno) {
        poner("resumen_$id", Resumen.serializer(), Fechado(resumen, reloj()))
    }

    /** El resumen sirve también para la tarjeta de "Mis empresas". */
    suspend fun guardarCompletos(id: Long, completos: DatosCompletos, turno: Int) = enTurno(turno) {
        val fecha = reloj()
        poner("completos_$id", DatosCompletos.serializer(), Fechado(completos, fecha))
        poner("resumen_$id", Resumen.serializer(), Fechado(completos.resumen, fecha))
    }

    /** La empresa ya no se puede ver. */
    suspend fun olvidar(id: Long, turno: Int) = enTurno(turno) { quitar(id) }

    /** Al cerrar la sesión. Espera a que termine: cuando otra persona puede entrar, ya no queda nada. */
    @Synchronized
    fun borrarTodo() {
        turno++
        memoria.clear()
        almacen.borrarTodo()
    }

    /** Mientras se guarda, [borrarTodo] espera; y si ya se borró, no se guarda. */
    private suspend fun enTurno(turno: Int, cambio: () -> Unit) = withContext(hilo) {
        synchronized(this@UltimosDatos) { if (turno == this@UltimosDatos.turno) cambio() }
    }

    private suspend fun <T> leer(nombre: String, forma: KSerializer<T>): Fechado<T>? = withContext(hilo) {
        synchronized(this@UltimosDatos) { buscar(nombre, forma) }
    }

    /** Cada nombre guarda siempre la misma clase de dato. */
    @Suppress("UNCHECKED_CAST")
    private fun <T> buscar(nombre: String, forma: KSerializer<T>): Fechado<T>? {
        memoria[nombre]?.let { return it as Fechado<T> }
        val texto = almacen.leer(nombre) ?: return null
        return try {
            formatoJson.decodeFromString(Fechado.serializer(forma), texto).also { memoria[nombre] = it }
        } catch (error: IllegalArgumentException) {
            // Está dañado o lo escribió otra versión de la app.
            almacen.borrar(nombre)
            null
        }
    }

    private fun <T> poner(nombre: String, forma: KSerializer<T>, dato: Fechado<T>) {
        memoria[nombre] = dato
        almacen.guardar(nombre, formatoJson.encodeToString(Fechado.serializer(forma), dato))
    }

    private fun quitar(id: Long) {
        for (nombre in listOf("resumen_$id", "completos_$id")) {
            memoria -= nombre
            almacen.borrar(nombre)
        }
    }

    private companion object {
        const val EMPRESAS = "empresas"
        val LISTA = ListSerializer(Empresa.serializer())
    }
}
