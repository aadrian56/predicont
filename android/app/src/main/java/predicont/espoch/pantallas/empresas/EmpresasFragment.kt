package predicont.espoch.pantallas.empresas

import android.os.Bundle
import android.view.View
import androidx.core.view.isInvisible
import androidx.core.view.isVisible
import androidx.fragment.app.Fragment
import androidx.fragment.app.viewModels
import predicont.espoch.R
import predicont.espoch.databinding.FragmentEmpresasBinding
import predicont.espoch.pantallas.comun.mostrar

/** La pantalla principal: las empresas de quien inició sesión y el botón para salir. */
class EmpresasFragment : Fragment(R.layout.fragment_empresas) {

    private val viewModel: EmpresasViewModel by viewModels { EmpresasViewModel.Fabrica }

    override fun onViewCreated(view: View, savedInstanceState: Bundle?) {
        super.onViewCreated(view, savedInstanceState)
        val vista = FragmentEmpresasBinding.bind(view)
        val lista = EmpresasAdapter()
        vista.lista.adapter = lista
        vista.salir.setOnClickListener { viewModel.salir() }

        viewModel.estado.observe(viewLifecycleOwner) { estado ->
            vista.progreso.isInvisible = !estado.cargando
            vista.mensaje.mostrar(estado.mensaje)
            vista.vacia.isVisible = estado.sinEmpresas
            lista.submitList(estado.empresas)
        }
    }

    /** Consulta cada vez que la pantalla vuelve a verse, por ejemplo al regresar a la app. */
    override fun onStart() {
        super.onStart()
        viewModel.cargar()
    }
}
