package predicont.espoch.pantallas.empresas

import android.os.Bundle
import android.os.SystemClock
import android.view.View
import androidx.core.view.isInvisible
import androidx.core.view.isVisible
import androidx.fragment.app.Fragment
import androidx.fragment.app.viewModels
import androidx.navigation.fragment.findNavController
import androidx.navigation.navOptions
import predicont.espoch.R
import predicont.espoch.databinding.FragmentEmpresasBinding
import predicont.espoch.datos.remoto.Empresa
import predicont.espoch.pantallas.comun.mostrar

/** La pantalla principal: las empresas de quien inició sesión y el botón para salir. */
class EmpresasFragment : Fragment(R.layout.fragment_empresas) {

    private val viewModel: EmpresasViewModel by viewModels { EmpresasViewModel.Fabrica }

    private var visibleDesde = 0L

    override fun onViewCreated(view: View, savedInstanceState: Bundle?) {
        super.onViewCreated(view, savedInstanceState)
        val vista = FragmentEmpresasBinding.bind(view)
        val lista = EmpresasAdapter(::abrir)
        vista.lista.adapter = lista
        vista.salir.setOnClickListener { if (!esDobleToque()) viewModel.salir() }

        vista.aviso.alReintentar(viewModel::cargar)
        viewModel.estado.observe(viewLifecycleOwner) { estado ->
            vista.progreso.isInvisible = !estado.cargando
            vista.mensaje.mostrar(estado.mensaje)
            vista.aviso.mostrar(estado.aviso)
            vista.vacia.isVisible = estado.sinEmpresas
            vista.ayuda.isInvisible = estado.empresas.isEmpty()
            lista.submitList(
                estado.empresas.mapIndexed { i, empresa ->
                    Tarjeta(empresa, estado.resumenes[empresa.id], amarilla = i % 2 == 0)
                },
            )
        }
    }

    /** Si se toca dos veces seguidas, launchSingleTop evita que se abra dos veces. */
    private fun abrir(empresa: Empresa) = findNavController().navigate(
        R.id.empresa,
        EmpresaFragment.argumentos(empresa),
        navOptions { launchSingleTop = true },
    )

    /** Consulta cada vez que la pantalla vuelve a verse, por ejemplo al regresar a la app. */
    override fun onStart() {
        super.onStart()
        visibleDesde = SystemClock.uptimeMillis()
        viewModel.cargar()
    }

    /**
     * "Salir" queda donde estaba "Mis empresas" en la pantalla de una empresa. Con un doble toque ahí, el
     * segundo caería en "Salir" y cerraría la sesión.
     */
    private fun esDobleToque() = SystemClock.uptimeMillis() - visibleDesde < DOBLE_TOQUE

    private companion object {
        /** En milisegundos. */
        const val DOBLE_TOQUE = 500
    }
}
