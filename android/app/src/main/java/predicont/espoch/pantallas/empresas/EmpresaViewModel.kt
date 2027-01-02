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
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import predicont.espoch.contenedor
import predicont.espoch.datos.DatosCompletos
import predicont.espoch.datos.EmpresaRepositorio
import predicont.espoch.datos.Partes
import predicont.espoch.datos.Respuesta
import predicont.espoch.datos.remoto.DatosEmpresa
import predicont.espoch.datos.remoto.Empresa
import predicont.espoch.datos.remoto.Presupuesto
import predicont.espoch.datos.remoto.Proyeccion
import predicont.espoch.datos.remoto.Resumen
import predicont.espoch.datos.remoto.formatoJson
import predicont.espoch.datos.yaNoSeVe
import predicont.espoch.pantallas.comun.Aviso
import predicont.espoch.pantallas.comun.ESPERA_DEL_AVISO
import predicont.espoch.pantallas.comun.Texto
import predicont.espoch.pantallas.comun.avisoDe
import predicont.espoch.pantallas.comun.avisoDeEspera
import predicont.espoch.pantallas.comun.mensaje

/**
 * Lo que se sabe de la empresa abierta. Cada dato está en `null` hasta que llega. [aviso]: no se pudo
 * consultar y se puede reintentar. [mensaje]: reintentar no lo arregla.
 */
data class EstadoEmpresa(
    val cargando: Boolean = false,
    val resumen: Resumen? = null,
    val presupuesto: Presupuesto? = null,
    val datos: DatosEmpresa? = null,
    val proyeccion: Proyeccion? = null,
    val mensaje: Texto? = null,
    val aviso: Aviso? = null,
)

/** La empresa abierta. Aquí se consulta, en un solo lugar, lo que muestran sus cuatro pestañas. */
class EmpresaViewModel(val empresa: Empresa, private val repositorio: EmpresaRepositorio) : ViewModel() {

    private val _estado = MutableLiveData(EstadoEmpresa())
    val estado: LiveData<EstadoEmpresa> = _estado

    private var consulta: Job? = null

    /**
     * Muestra enseguida lo último guardado y pide los cuatro datos. Si llegan todos, los cambia; si falla
     * alguno, quedan los guardados. Sin nada guardado, cada dato se ve apenas llega.
     */
    fun cargar() {
        if (consulta?.isActive == true) return

        cambiar { copy(cargando = true, mensaje = null, aviso = aviso?.mientrasConsulta()) }
        consulta = viewModelScope.launch {
            val guardados = repositorio.ultimosCompletos(empresa.id)
            if (guardados != null) cambiar { con(guardados.datos) }
            val espera = launch {
                delay(ESPERA_DEL_AVISO)
                if (guardados != null) cambiar { copy(aviso = aviso ?: avisoDeEspera(guardados.fecha)) }
            }

            var llegaron = Partes()
            val respuestas = repositorio.completos(empresa.id) { partes ->
                llegaron = partes
                if (guardados == null) cambiar { con(partes) }
            }
            espera.cancel()
            terminar(respuestas, llegaron, guardados?.fecha)
        }
    }

    /** Aunque fallen varias, sale un solo aviso. Si la empresa ya no se puede ver, se borra lo que se veía. */
    private fun terminar(respuestas: List<Respuesta<*>>, llegaron: Partes, fecha: Long?) {
        val completos = llegaron.completos()
        val negada = respuestas.find(::yaNoSeVe)
        val aviso = respuestas.firstNotNullOfOrNull { avisoDe(it, fecha, llegoUnaParte = llegaron != Partes()) }
        when {
            negada != null -> _estado.value = EstadoEmpresa(mensaje = mensaje(negada))
            completos != null -> _estado.value = EstadoEmpresa().con(completos)
            // Solo lo de este intento: lo que llegó en otro no tiene por qué cuadrar.
            fecha == null -> _estado.value = EstadoEmpresa(aviso = aviso, mensaje = sinAviso(aviso, respuestas)).con(llegaron)
            else -> cambiar { copy(cargando = false, aviso = aviso, mensaje = sinAviso(aviso, respuestas)) }
        }
    }

    /** Si no hay un aviso, lo que contestó la API: por ejemplo, que la sesión se cerró. */
    private fun sinAviso(aviso: Aviso?, respuestas: List<Respuesta<*>>): Texto? =
        if (aviso != null) null else respuestas.firstNotNullOfOrNull { mensaje(it) }

    private fun EstadoEmpresa.con(todo: DatosCompletos) = copy(
        resumen = todo.resumen,
        presupuesto = todo.presupuesto,
        datos = todo.datos,
        proyeccion = todo.proyeccion,
    )

    /** Lo que todavía no llega queda como estaba. */
    private fun EstadoEmpresa.con(partes: Partes) = copy(
        resumen = partes.resumen ?: resumen,
        presupuesto = partes.presupuesto ?: presupuesto,
        datos = partes.datos ?: datos,
        proyeccion = partes.proyeccion ?: proyeccion,
    )

    private fun cambiar(cambio: EstadoEmpresa.() -> EstadoEmpresa) {
        _estado.value = checkNotNull(_estado.value).cambio()
    }

    companion object {
        /** El argumento con que EmpresaFragment recibe la empresa, como JSON. */
        const val EMPRESA = "empresa"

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
