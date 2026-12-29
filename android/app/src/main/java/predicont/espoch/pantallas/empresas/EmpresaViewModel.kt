package predicont.espoch.pantallas.empresas

import androidx.fragment.app.Fragment
import androidx.fragment.app.viewModels
import androidx.lifecycle.LiveData
import androidx.lifecycle.MutableLiveData
import androidx.lifecycle.ViewModel
import androidx.lifecycle.createSavedStateHandle
import androidx.lifecycle.viewModelScope
import androidx.lifecycle.viewmodel.initializer
import androidx.lifecycle.viewmodel.viewModelFactory
import kotlinx.coroutines.Job
import kotlinx.coroutines.async
import kotlinx.coroutines.awaitAll
import kotlinx.coroutines.launch
import predicont.espoch.contenedor
import predicont.espoch.datos.EmpresaRepositorio
import predicont.espoch.datos.Respuesta
import predicont.espoch.datos.remoto.DatosEmpresa
import predicont.espoch.datos.remoto.Empresa
import predicont.espoch.datos.remoto.Presupuesto
import predicont.espoch.datos.remoto.Proyeccion
import predicont.espoch.datos.remoto.Resumen
import predicont.espoch.datos.remoto.formatoJson
import predicont.espoch.pantallas.comun.Texto
import predicont.espoch.pantallas.comun.mensaje

/** Lo que se sabe de la empresa abierta. Cada dato está en `null` hasta que llega. */
data class EstadoEmpresa(
    val cargando: Boolean = false,
    val resumen: Resumen? = null,
    val presupuesto: Presupuesto? = null,
    val datos: DatosEmpresa? = null,
    val proyeccion: Proyeccion? = null,
    val mensaje: Texto? = null,
)

/** La empresa abierta. Aquí se consulta, en un solo lugar, lo que muestran sus cuatro pestañas. */
class EmpresaViewModel(val empresa: Empresa, private val repositorio: EmpresaRepositorio) : ViewModel() {

    private val _estado = MutableLiveData(EstadoEmpresa())
    val estado: LiveData<EstadoEmpresa> = _estado

    private var consulta: Job? = null

    /** Pide los cuatro datos a la vez y muestra cada uno apenas llega. Mientras tanto se ve lo anterior. */
    fun cargar() {
        if (consulta?.isActive == true) return

        cambiar { copy(cargando = true, mensaje = null) }
        consulta = viewModelScope.launch {
            val id = empresa.id
            val respuestas = awaitAll(
                async { recibir(repositorio.resumen(id)) { copy(resumen = it) } },
                async { recibir(repositorio.presupuesto(id)) { copy(presupuesto = it) } },
                async { recibir(repositorio.datos(id)) { copy(datos = it) } },
                async { recibir(repositorio.proyeccion(id)) { copy(proyeccion = it) } },
            )
            terminar(respuestas)
        }
    }

    private fun <T> recibir(respuesta: Respuesta<T>, guardar: EstadoEmpresa.(T) -> EstadoEmpresa): Respuesta<T> {
        if (respuesta is Respuesta.Exito) cambiar { guardar(respuesta.datos) }
        return respuesta
    }

    /** Aunque fallen varias, sale un solo mensaje. Si la empresa ya no se puede ver, se borra lo que se veía. */
    private fun terminar(respuestas: List<Respuesta<*>>) {
        val negada = respuestas.find { it is Respuesta.Rechazada && it.codigo in YA_NO_SE_VE }
        if (negada != null) {
            _estado.value = EstadoEmpresa(mensaje = mensaje(negada))
        } else {
            cambiar { copy(cargando = false, mensaje = respuestas.firstNotNullOfOrNull { mensaje(it) }) }
        }
    }

    private fun cambiar(cambio: EstadoEmpresa.() -> EstadoEmpresa) {
        _estado.value = checkNotNull(_estado.value).cambio()
    }

    companion object {
        /** El argumento con que EmpresaFragment recibe la empresa, como JSON. */
        const val EMPRESA = "empresa"

        /** 403: perdió el acceso. 404: la empresa o su proyección ya no existen. */
        private val YA_NO_SE_VE = setOf(403, 404)

        val Fabrica = viewModelFactory {
            initializer {
                val empresa = checkNotNull(createSavedStateHandle().get<String>(EMPRESA))
                EmpresaViewModel(formatoJson.decodeFromString(empresa), contenedor.empresaRepositorio)
            }
        }
    }
}

/**
 * Para las pestañas: el mismo EmpresaViewModel de la empresa abierta. Cada pestaña está dentro del
 * contenedor de pestañas, y este, dentro de EmpresaFragment.
 */
fun Fragment.empresaViewModel(): Lazy<EmpresaViewModel> = viewModels(
    ownerProducer = { requireParentFragment().requireParentFragment() },
    factoryProducer = { EmpresaViewModel.Fabrica },
)
