package predicont.espoch.datos

import kotlinx.coroutines.async
import kotlinx.coroutines.awaitAll
import kotlinx.coroutines.coroutineScope
import predicont.espoch.datos.remoto.ApiPredicont
import predicont.espoch.datos.remoto.Consultas
import predicont.espoch.datos.remoto.DatosEmpresa
import predicont.espoch.datos.remoto.Empresa
import predicont.espoch.datos.remoto.Presupuesto
import predicont.espoch.datos.remoto.Proyeccion
import predicont.espoch.datos.remoto.Resumen

/** Lo que ya llegó de una empresa. Cada dato está en `null` hasta que llega. */
data class Partes(
    val resumen: Resumen? = null,
    val presupuesto: Presupuesto? = null,
    val datos: DatosEmpresa? = null,
    val proyeccion: Proyeccion? = null,
) {
    /** Los cuatro, o `null` si falta alguno. */
    fun completos(): DatosCompletos? = DatosCompletos(
        resumen ?: return null,
        presupuesto ?: return null,
        datos ?: return null,
        proyeccion ?: return null,
    )
}

/** Todo lo que la app sabe de las empresas pasa por aquí: lo que contesta la API y lo último guardado. */
class EmpresaRepositorio(
    private val api: ApiPredicont,
    private val consultas: Consultas,
    private val ultimos: UltimosDatos,
) {
    /** Las empresas que puede ver quien inició sesión. Quedan guardadas. */
    suspend fun empresas(): Respuesta<List<Empresa>> {
        val turno = ultimos.turno
        val respuesta = consultas.consultar { api.empresas() }
        if (respuesta is Respuesta.Exito) ultimos.guardarEmpresas(respuesta.datos, turno)
        return respuesta
    }

    /** Para la tarjeta de "Mis empresas". Queda guardado. */
    suspend fun resumen(id: Long): Respuesta<Resumen> {
        val turno = ultimos.turno
        val respuesta = consultas.consultar { api.resumen(id) }
        when {
            respuesta is Respuesta.Exito -> ultimos.guardarResumen(id, respuesta.datos, turno)
            yaNoSeVe(respuesta) -> ultimos.olvidar(id, turno)
        }
        return respuesta
    }

    suspend fun presupuesto(id: Long): Respuesta<Presupuesto> = consultas.consultar { api.presupuesto(id) }

    suspend fun datos(id: Long): Respuesta<DatosEmpresa> = consultas.consultar { api.datos(id) }

    suspend fun proyeccion(id: Long): Respuesta<Proyeccion> = consultas.consultar { api.proyeccion(id) }

    /**
     * Pide los cuatro datos de una empresa a la vez y avisa con [alLlegar] cada vez que llega uno. Se guardan
     * juntos, y solo si llegan todos: así, lo que se ve sin conexión siempre cuadra.
     */
    suspend fun completos(id: Long, alLlegar: (Partes) -> Unit): List<Respuesta<*>> {
        val turno = ultimos.turno
        var partes = Partes()
        fun <T> recibir(respuesta: Respuesta<T>, agregar: Partes.(T) -> Partes): Respuesta<T> {
            if (respuesta is Respuesta.Exito) {
                partes = partes.agregar(respuesta.datos)
                alLlegar(partes)
            }
            return respuesta
        }

        val respuestas = coroutineScope {
            awaitAll(
                async { recibir(consultas.consultar { api.resumen(id) }) { copy(resumen = it) } },
                async { recibir(presupuesto(id)) { copy(presupuesto = it) } },
                async { recibir(datos(id)) { copy(datos = it) } },
                async { recibir(proyeccion(id)) { copy(proyeccion = it) } },
            )
        }
        val completos = partes.completos()
        when {
            completos != null -> ultimos.guardarCompletos(id, completos, turno)
            respuestas.any(::yaNoSeVe) -> ultimos.olvidar(id, turno)
        }
        return respuestas
    }

    suspend fun ultimasEmpresas(): Fechado<List<Empresa>>? = ultimos.empresas()

    suspend fun ultimoResumen(id: Long): Fechado<Resumen>? = ultimos.resumen(id)

    suspend fun ultimosCompletos(id: Long): Fechado<DatosCompletos>? = ultimos.completos(id)
}

/** 403: perdió el acceso. 404: la empresa o su proyección ya no existen. */
fun yaNoSeVe(respuesta: Respuesta<*>): Boolean = respuesta is Respuesta.Rechazada && respuesta.codigo in setOf(403, 404)
