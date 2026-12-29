package predicont.espoch.pantallas.empresas

import androidx.lifecycle.LiveData
import androidx.lifecycle.MutableLiveData
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import androidx.lifecycle.viewmodel.initializer
import androidx.lifecycle.viewmodel.viewModelFactory
import kotlinx.coroutines.Job
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.launch
import predicont.espoch.contenedor
import predicont.espoch.datos.EmpresaRepositorio
import predicont.espoch.datos.Respuesta
import predicont.espoch.datos.SesionRepositorio
import predicont.espoch.datos.remoto.Empresa
import predicont.espoch.datos.remoto.Resumen
import predicont.espoch.pantallas.comun.Texto
import predicont.espoch.pantallas.comun.mensaje

/**
 * Lo que muestra "Mis empresas". [resumenes]: los que ya llegaron, según el id de su empresa.
 * [sinEmpresas]: la API contestó y no hay ninguna asignada.
 */
data class EstadoEmpresas(
    val cargando: Boolean = false,
    val empresas: List<Empresa> = emptyList(),
    val resumenes: Map<Long, Resumen> = emptyMap(),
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

    /** Pide las empresas y después sus resúmenes. Si falla, conserva las que ya se veían. */
    fun cargar() {
        if (consulta?.isActive == true) return

        cambiar { copy(cargando = true, mensaje = null) }
        consulta = viewModelScope.launch {
            val respuesta = repositorio.empresas()
            if (respuesta is Respuesta.Exito) mostrar(respuesta.datos)
            cambiar { copy(cargando = false, mensaje = mensaje(respuesta)) }
        }
    }

    /** Las empresas se ven apenas llegan. Los resúmenes se piden a la vez, y cada tarjeta se llena con el suyo. */
    private suspend fun mostrar(empresas: List<Empresa>) = coroutineScope {
        val conProyeccion = empresas.filter { it.tieneProyeccion }.map { it.id }
        cambiar {
            copy(
                empresas = empresas,
                resumenes = resumenes.filterKeys { it in conProyeccion },
                sinEmpresas = empresas.isEmpty(),
            )
        }
        for (id in conProyeccion) launch { guardarResumen(id, repositorio.resumen(id)) }
    }

    /** Si falla, esa empresa queda solo con su nombre, aunque antes tuviera datos: es lo que pide el PLAN. */
    private fun guardarResumen(id: Long, respuesta: Respuesta<Resumen>) = cambiar {
        copy(resumenes = if (respuesta is Respuesta.Exito) resumenes + (id to respuesta.datos) else resumenes - id)
    }

    private fun cambiar(cambio: EstadoEmpresas.() -> EstadoEmpresas) {
        _estado.value = checkNotNull(_estado.value).cambio()
    }

    /** Al cerrarse la sesión, PrincipalActivity vuelve al inicio. */
    fun salir() = sesion.cerrar()

    companion object {
        val Fabrica = viewModelFactory {
            initializer { EmpresasViewModel(contenedor.empresaRepositorio, contenedor.sesionRepositorio) }
        }
    }
}
