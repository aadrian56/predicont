package predicont.espoch.pantallas.empresas

import android.content.Context
import android.os.Bundle
import android.os.SystemClock
import android.view.View
import androidx.core.os.bundleOf
import androidx.core.view.isVisible
import androidx.fragment.app.Fragment
import androidx.fragment.app.viewModels
import androidx.navigation.fragment.NavHostFragment
import androidx.navigation.fragment.findNavController
import androidx.navigation.ui.onNavDestinationSelected
import androidx.navigation.ui.setupWithNavController
import predicont.espoch.R
import predicont.espoch.databinding.FragmentEmpresaBinding
import predicont.espoch.datos.remoto.Empresa
import predicont.espoch.datos.remoto.formatoJson
import predicont.espoch.pantallas.comun.mostrar
import predicont.espoch.pantallas.comun.nombrePestana
import predicont.espoch.pantallas.comun.nombreTipoPeriodo

/**
 * Una empresa abierta. La cabecera y el menú quedan fijos: al tocar el menú cambia solo la pestaña,
 * que está en el medio. La carga y los errores de las cuatro pestañas se muestran aquí.
 */
class EmpresaFragment : Fragment(R.layout.fragment_empresa) {

    private val viewModel: EmpresaViewModel by viewModels { EmpresaViewModel.Fabrica }

    private var visibleDesde = 0L

    override fun onViewCreated(view: View, savedInstanceState: Bundle?) {
        super.onViewCreated(view, savedInstanceState)
        val vista = FragmentEmpresaBinding.bind(view)
        val empresa = viewModel.empresa
        vista.nombre.text = empresa.nombre
        vista.tipo.text = requireContext().tipoYUnidad(empresa)
        // Con su destino, y no solo "atrás": si se toca dos veces seguidas, no retrocede de más.
        vista.irAMisEmpresas.setOnClickListener { findNavController().popBackStack(R.id.mis_empresas, false) }

        // Las pestañas tienen su propia navegación. Por eso el atrás del celular vuelve primero a
        // "Resumen" y, desde ahí, a "Mis empresas".
        vista.menu.menu.findItem(R.id.detalle).setTitle(nombrePestana(empresa.tipoPeriodo))
        val pestanas = vista.contenedorPestanas.getFragment<NavHostFragment>().navController
        vista.menu.setupWithNavController(pestanas)
        vista.menu.setOnItemSelectedListener { !esDobleToque() && it.onNavDestinationSelected(pestanas) }

        viewModel.estado.observe(viewLifecycleOwner) { estado ->
            vista.progreso.isVisible = estado.cargando
            vista.mensaje.mostrar(estado.mensaje)
        }
    }

    /** Consulta al abrir la empresa y al volver a la app, pero no al cambiar de pestaña. */
    override fun onStart() {
        super.onStart()
        visibleDesde = SystemClock.uptimeMillis()
        viewModel.cargar()
    }

    /**
     * El menú queda donde estaban las últimas tarjetas de "Mis empresas". Con un doble toque en una de
     * ellas, el segundo caería en el menú y abriría otra pestaña.
     */
    private fun esDobleToque() = SystemClock.uptimeMillis() - visibleDesde < DOBLE_TOQUE

    companion object {
        /** En milisegundos, igual que en "Mis empresas". */
        private const val DOBLE_TOQUE = 500

        /** Va la empresa completa: así la cabecera se ve sin esperar a la API. */
        fun argumentos(empresa: Empresa): Bundle =
            bundleOf(EmpresaViewModel.EMPRESA to formatoJson.encodeToString(empresa))
    }
}

/** "Mensual · cajas", para la cabecera y para la tarjeta de la empresa. */
fun Context.tipoYUnidad(empresa: Empresa): String =
    getString(R.string.tipo_y_unidad, getString(nombreTipoPeriodo(empresa.tipoPeriodo)), empresa.unidadMedida)
