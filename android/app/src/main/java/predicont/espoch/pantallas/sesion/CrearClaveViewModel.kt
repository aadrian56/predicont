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
import predicont.espoch.datos.Respuesta
import predicont.espoch.datos.SesionRepositorio
import predicont.espoch.pantallas.comun.Texto
import predicont.espoch.pantallas.comun.mensaje

/** Lo que muestra "Crea tu contraseña". */
data class EstadoCrearClave(
    val enviando: Boolean = false,
    val cumplidas: Set<ReglaClave> = emptySet(),
    /** Se quiso guardar sin cumplir todas: las que faltan salen en rojo. */
    val resaltarFaltan: Boolean = false,
    val errorNueva: Texto? = null,
    val mensaje: Texto? = null,
    /** La temporal ya no sirve: hay que volver al inicio de sesión con este aviso. */
    val volverCon: Texto? = null,
)

/** La contraseña nueva queda solo aquí, en memoria, y se borra al salir de la pantalla. */
class CrearClaveViewModel(private val sesion: SesionRepositorio) : ViewModel() {

    var nueva = ""
        private set
    var repetida = ""
        private set

    private val _estado = MutableLiveData(EstadoCrearClave())
    val estado: LiveData<EstadoCrearClave> = _estado

    private val enviando get() = _estado.value?.enviando == true

    /** Al corregir se quitan los errores. */
    fun escribir(nueva: String, repetida: String) {
        this.nueva = nueva
        this.repetida = repetida
        _estado.value = EstadoCrearClave(enviando = enviando, cumplidas = reglas(nueva, repetida))
    }

    /** Si falta una regla, la resalta sin enviar nada. Al guardarla, PrincipalActivity cambia de pantalla. */
    fun guardar(usuario: String, temporal: String) {
        if (enviando) return

        val cumplidas = reglas(nueva, repetida)
        if (cumplidas.size < ReglaClave.entries.size) {
            _estado.value = EstadoCrearClave(cumplidas = cumplidas, resaltarFaltan = true)
            return
        }

        _estado.value = EstadoCrearClave(enviando = true, cumplidas = cumplidas)
        viewModelScope.launch { _estado.value = resultado(sesion.crearClave(usuario, temporal, nueva)) }
    }

    /** Un 401 y un 403 dicen que la temporal ya no sirve. Con lo demás se puede volver a intentar aquí. */
    private fun resultado(respuesta: Respuesta<*>): EstadoCrearClave {
        val estado = EstadoCrearClave(cumplidas = reglas(nueva, repetida))
        if (respuesta is Respuesta.Rechazada) {
            val motivos = respuesta.motivosPorCampo["nueva"]
            when {
                respuesta.codigo == 400 && motivos != null ->
                    return estado.copy(errorNueva = Texto.DeLaApi(motivos.joinToString("\n")))
                respuesta.codigo == 401 ->
                    return estado.copy(volverCon = Texto.Propio(R.string.clave_temporal_no_sirve))
                respuesta.codigo == 403 -> return estado.copy(volverCon = mensaje(respuesta))
            }
        }
        return estado.copy(mensaje = mensaje(respuesta))
    }

    companion object {
        val Fabrica = viewModelFactory { initializer { CrearClaveViewModel(contenedor.sesionRepositorio) } }
    }
}
