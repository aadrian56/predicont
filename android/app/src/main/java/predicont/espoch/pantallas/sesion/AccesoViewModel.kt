package predicont.espoch.pantallas.sesion

import androidx.lifecycle.LiveData
import androidx.lifecycle.MutableLiveData
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import androidx.lifecycle.viewmodel.initializer
import androidx.lifecycle.viewmodel.viewModelFactory
import kotlinx.coroutines.launch
import predicont.espoch.R
import predicont.espoch.contenedor
import predicont.espoch.datos.EstadoSesion
import predicont.espoch.datos.Respuesta
import predicont.espoch.datos.SesionRepositorio
import predicont.espoch.pantallas.comun.Texto
import predicont.espoch.pantallas.comun.mensaje

/** Lo que muestra el inicio de sesión. */
data class EstadoAcceso(
    val enviando: Boolean = false,
    val errorUsuario: Texto? = null,
    val errorClave: Texto? = null,
    val mensaje: Texto? = null,
)

/**
 * Lo comparten las pantallas de acceso. El usuario y la contraseña quedan solo aquí, en memoria, y
 * se borran al entrar.
 */
class AccesoViewModel(private val sesion: SesionRepositorio) : ViewModel() {

    var usuario = ""
    var clave = ""

    private val _estado = MutableLiveData(EstadoAcceso())
    val estado: LiveData<EstadoAcceso> = _estado

    init {
        viewModelScope.launch {
            sesion.estado.collect { ahora ->
                if (ahora is EstadoSesion.Abierta) {
                    usuario = ""
                    clave = ""
                }
                val laCerroLaApi = ahora == EstadoSesion.Cerrada(porLaApi = true)
                val aviso = Texto.Propio(R.string.sesion_cerrada).takeIf { laCerroLaApi }
                _estado.value = EstadoAcceso(mensaje = aviso)
            }
        }
    }

    /** Si falta un dato, lo dice sin enviar nada. Al entrar, PrincipalActivity cambia de pantalla. */
    fun entrar() {
        if (_estado.value?.enviando == true) return

        val faltaUsuario = Texto.Propio(R.string.inicio_falta_usuario).takeIf { usuario.isBlank() }
        val faltaClave = Texto.Propio(R.string.inicio_falta_clave).takeIf { clave.isEmpty() }
        if (faltaUsuario != null || faltaClave != null) {
            _estado.value = EstadoAcceso(errorUsuario = faltaUsuario, errorClave = faltaClave)
            return
        }

        _estado.value = EstadoAcceso(enviando = true)
        viewModelScope.launch { _estado.value = resultado(sesion.iniciar(usuario, clave)) }
    }

    /** Un 400 trae el motivo de cada campo, y sale debajo de él. Lo demás va en un solo mensaje. */
    private fun resultado(respuesta: Respuesta<*>): EstadoAcceso {
        if (respuesta is Respuesta.Rechazada && respuesta.codigo == 400) {
            val errorUsuario = motivo(respuesta, "username")
            val errorClave = motivo(respuesta, "password")
            if (errorUsuario != null || errorClave != null) {
                return EstadoAcceso(errorUsuario = errorUsuario, errorClave = errorClave)
            }
        }
        return EstadoAcceso(mensaje = mensaje(respuesta, alIniciarSesion = true))
    }

    private fun motivo(respuesta: Respuesta.Rechazada, campo: String): Texto? =
        respuesta.motivosPorCampo[campo]?.let { Texto.DeLaApi(it.joinToString(" ")) }

    companion object {
        val Fabrica = viewModelFactory { initializer { AccesoViewModel(contenedor.sesionRepositorio) } }
    }
}
