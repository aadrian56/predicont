package predicont.espoch.pantallas.empresas

import androidx.lifecycle.LiveData
import androidx.lifecycle.MutableLiveData
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import androidx.lifecycle.viewmodel.initializer
import androidx.lifecycle.viewmodel.viewModelFactory
import kotlinx.coroutines.Job
import kotlinx.coroutines.launch
import predicont.espoch.contenedor
import predicont.espoch.datos.EmpresaRepositorio
import predicont.espoch.datos.Respuesta
import predicont.espoch.datos.SesionRepositorio
import predicont.espoch.datos.remoto.Empresa
import predicont.espoch.pantallas.comun.Texto
import predicont.espoch.pantallas.comun.mensaje

/** Lo que muestra "Mis empresas". [sinEmpresas]: la API contestó y no hay ninguna asignada. */
data class EstadoEmpresas(
    val cargando: Boolean = false,
    val empresas: List<Empresa> = emptyList(),
    val sinEmpresas: Boolean = false,
    val mensaje: Texto? = null,
)

class EmpresasViewModel(
    private val repositorio: EmpresaRepositorio,
    private val sesion: SesionRepositorio,
) : ViewModel() {

    private val _estado = MutableLiveData(EstadoEmpresas())
    val estado: LiveData<EstadoEmpresas> = _estado

    private var consulta: Job? = null

    /** Pide las empresas. Si falla, conserva las que ya se veían. */
    fun cargar() {
        if (consulta?.isActive == true) return

        val anterior = _estado.value ?: EstadoEmpresas()
        _estado.value = anterior.copy(cargando = true, mensaje = null)
        consulta = viewModelScope.launch {
            val respuesta = repositorio.empresas()
            _estado.value = if (respuesta is Respuesta.Exito) {
                EstadoEmpresas(empresas = respuesta.datos, sinEmpresas = respuesta.datos.isEmpty())
            } else {
                anterior.copy(mensaje = mensaje(respuesta))
            }
        }
    }

    /** Al cerrarse la sesión, PrincipalActivity vuelve al inicio. */
    fun salir() = sesion.cerrar()

    companion object {
        val Fabrica = viewModelFactory {
            initializer { EmpresasViewModel(contenedor.empresaRepositorio, contenedor.sesionRepositorio) }
        }
    }
}
