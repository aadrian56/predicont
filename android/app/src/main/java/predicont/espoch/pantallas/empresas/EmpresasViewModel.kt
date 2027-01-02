package predicont.espoch.pantallas.empresas

import androidx.lifecycle.LiveData
import androidx.lifecycle.MutableLiveData
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import androidx.lifecycle.viewmodel.initializer
import androidx.lifecycle.viewmodel.viewModelFactory
import kotlinx.coroutines.Job
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import predicont.espoch.contenedor
import predicont.espoch.datos.EmpresaRepositorio
import predicont.espoch.datos.Respuesta
import predicont.espoch.datos.SesionRepositorio
import predicont.espoch.datos.remoto.Empresa
import predicont.espoch.datos.remoto.Resumen
import predicont.espoch.datos.yaNoSeVe
import predicont.espoch.pantallas.comun.Aviso
import predicont.espoch.pantallas.comun.ESPERA_DEL_AVISO
import predicont.espoch.pantallas.comun.Texto
import predicont.espoch.pantallas.comun.avisoDe
import predicont.espoch.pantallas.comun.avisoDeEspera
import predicont.espoch.pantallas.comun.mensaje

/**
 * Lo que muestra "Mis empresas". [resumenes]: los que ya llegaron, según el id de su empresa.
 * [sinEmpresas]: la API contestó y no hay ninguna asignada. [aviso]: no se pudo consultar y se puede
 * reintentar. [mensaje]: reintentar no lo arregla.
 */
data class EstadoEmpresas(
    val cargando: Boolean = false,
    val empresas: List<Empresa> = emptyList(),
    val resumenes: Map<Long, Resumen> = emptyMap(),
    val sinEmpresas: Boolean = false,
    val mensaje: Texto? = null,
    val aviso: Aviso? = null,
)

class EmpresasViewModel(
    private val repositorio: EmpresaRepositorio,
    private val sesion: SesionRepositorio,
) : ViewModel() {

    private val _estado = MutableLiveData(EstadoEmpresas())
    val estado: LiveData<EstadoEmpresas> = _estado

    private var consulta: Job? = null

    /**
     * De lo que se ve, la fecha de lo que todavía no se actualiza: la lista, con la clave `null`, y el
     * resumen de cada empresa.
     */
    private val pendientes = mutableMapOf<Long?, Long>()

    /** Muestra enseguida lo último guardado, y pide las empresas y después sus resúmenes. */
    fun cargar() {
        if (consulta?.isActive == true) return

        cambiar { copy(cargando = true, mensaje = null, aviso = aviso?.mientrasConsulta()) }
        consulta = viewModelScope.launch {
            pendientes.clear()
            repositorio.ultimasEmpresas()?.let {
                pendientes[null] = it.fecha
                mostrar(it.datos)
            }
            val espera = launch {
                delay(ESPERA_DEL_AVISO)
                pendientes.values.minOrNull()?.let { cambiar { copy(aviso = aviso ?: avisoDeEspera(it)) } }
            }

            val respuesta = repositorio.empresas()
            // Si falló la lista, la fecha es la más antigua de lo que se ve; si falló un resumen, la suya.
            val falla = if (respuesta is Respuesta.Exito) {
                pendientes -= null
                mostrar(respuesta.datos)
                pedirResumenes(respuesta.datos)
            } else {
                respuesta
            }
            espera.cancel()
            val aviso = falla?.let { avisoDe(it, pendientes.values.minOrNull()) }
            cambiar { copy(cargando = false, aviso = aviso, mensaje = if (aviso == null) mensaje(respuesta) else null) }
        }
    }

    /** Las empresas, cada una con el último resumen que se guardó. */
    private suspend fun mostrar(empresas: List<Empresa>) {
        val guardados = empresas.filter { it.tieneProyeccion }.map { it.id }
            .mapNotNull { id -> repositorio.ultimoResumen(id)?.let { id to it } }.toMap()
        pendientes.keys.retainAll { it == null }
        guardados.forEach { (id, resumen) -> pendientes[id] = resumen.fecha }
        cambiar {
            copy(empresas = empresas, resumenes = guardados.mapValues { it.value.datos }, sinEmpresas = empresas.isEmpty())
        }
    }

    /**
     * Se piden a la vez, y cada tarjeta se llena con el suyo. Si uno falla, queda el último guardado y se
     * devuelve la falla. Si nunca llegó, esa empresa queda solo con su nombre: es lo que pide el PLAN.
     */
    private suspend fun pedirResumenes(empresas: List<Empresa>): Respuesta<*>? {
        var falla: Respuesta<*>? = null
        coroutineScope {
            for (id in empresas.filter { it.tieneProyeccion }.map { it.id }) launch {
                val respuesta = repositorio.resumen(id)
                when {
                    respuesta is Respuesta.Exito -> {
                        pendientes -= id
                        cambiar { copy(resumenes = resumenes + (id to respuesta.datos)) }
                    }
                    yaNoSeVe(respuesta) -> {
                        pendientes -= id
                        cambiar { copy(resumenes = resumenes - id) }
                    }
                    id in pendientes -> falla = respuesta
                }
            }
        }
        return falla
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
