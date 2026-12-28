package predicont.espoch.datos

import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import predicont.espoch.datos.local.AlmacenSesion
import predicont.espoch.datos.remoto.ApiPredicont
import predicont.espoch.datos.remoto.Consultas
import predicont.espoch.datos.remoto.Credenciales
import predicont.espoch.datos.remoto.Tokens

/** Si hay una sesión abierta y, cuando no la hay, por qué. */
sealed interface EstadoSesion {

    data class Abierta(val tokens: Tokens) : EstadoSesion

    /** Con [porLaApi], no la cerró la persona: el inicio de sesión se lo explica. */
    data class Cerrada(val porLaApi: Boolean = false) : EstadoSesion
}

/** Abre y cierra la sesión. Es el único lugar que lo hace; las pantallas solo miran [estado]. */
class SesionRepositorio(
    private val api: ApiPredicont,
    private val consultas: Consultas,
    private val almacen: AlmacenSesion,
) {
    private val _estado = MutableStateFlow(
        almacen.leer()?.let { EstadoSesion.Abierta(it) } ?: EstadoSesion.Cerrada(),
    )
    val estado: StateFlow<EstadoSesion> = _estado.asStateFlow()

    /** Los tokens en uso, o `null` si la sesión está cerrada. */
    val tokens: Tokens? get() = (estado.value as? EstadoSesion.Abierta)?.tokens

    /** Si la API acepta los datos, abre la sesión. La contraseña no se guarda. */
    suspend fun iniciar(usuario: String, clave: String): Respuesta<Tokens> {
        val respuesta = consultas.consultar { api.iniciarSesion(Credenciales(usuario, clave)) }
        if (respuesta is Respuesta.Exito) guardar(respuesta.datos)
        return respuesta
    }

    /** Abre la sesión con los tokens que entregó la API. */
    @Synchronized
    fun guardar(tokens: Tokens) {
        almacen.guardar(tokens)
        _estado.value = EstadoSesion.Abierta(tokens)
    }

    /** La cierra la persona, con el botón "Salir". */
    @Synchronized
    fun cerrar() = cerrar(porLaApi = false)

    /**
     * Cambia los tokens por los renovados. Si la persona salió mientras se renovaba, se descartan:
     * al guardarlos, la sesión se abriría sola.
     */
    @Synchronized
    fun reemplazar(anteriores: Tokens, nuevos: Tokens) {
        if (tokens == anteriores) guardar(nuevos)
    }

    /** La cierra porque la API ya no acepta los tokens [rechazados]. */
    @Synchronized
    fun cerrarPorLaApi(rechazados: Tokens) {
        if (tokens == rechazados) cerrar(porLaApi = true)
    }

    /** Todos los cierres pasan por aquí. */
    private fun cerrar(porLaApi: Boolean) {
        almacen.borrar()
        _estado.value = EstadoSesion.Cerrada(porLaApi)
    }
}
