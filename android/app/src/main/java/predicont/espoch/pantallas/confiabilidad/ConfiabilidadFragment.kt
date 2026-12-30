package predicont.espoch.pantallas.confiabilidad

import android.os.Bundle
import android.view.View
import androidx.core.view.isVisible
import androidx.fragment.app.Fragment
import predicont.espoch.R
import predicont.espoch.databinding.FragmentConfiabilidadBinding
import predicont.espoch.datos.remoto.Proyeccion
import predicont.espoch.pantallas.comun.mostrar
import predicont.espoch.pantallas.empresas.EmpresaViewModel
import predicont.espoch.pantallas.empresas.empresaViewModel

/** La pestaña "Confiabilidad": qué tan segura es la proyección. */
class ConfiabilidadFragment : Fragment(R.layout.fragment_confiabilidad) {

    private val abierta: EmpresaViewModel by empresaViewModel()

    override fun onViewCreated(view: View, savedInstanceState: Bundle?) {
        super.onViewCreated(view, savedInstanceState)
        val vista = FragmentConfiabilidadBinding.bind(view)

        // Sin la proyección no se dibuja nada: la carga y los errores los muestra EmpresaFragment.
        abierta.estado.observe(viewLifecycleOwner) { estado ->
            val proyeccion = estado.proyeccion
            vista.contenido.isVisible = proyeccion != null
            if (proyeccion != null) mostrar(vista, proyeccion)
        }
    }

    private fun mostrar(vista: FragmentConfiabilidadBinding, proyeccion: Proyeccion) {
        val confiabilidad = confiabilidad(abierta.empresa.tipoPeriodo, proyeccion)
        val nivel = confiabilidad.nivel
        val porcentaje = confiabilidad.porcentaje

        // Si no aplica, va el motivo solo. Si falta calcularla, el aviso va al lado del medidor sin aguja.
        vista.medidorConTexto.isVisible = porcentaje != null
        vista.motivo.mostrar(confiabilidad.aviso.takeIf { porcentaje == null })
        if (porcentaje == null) return

        vista.medidor.mostrar(proyeccion.r2, nivel, porcentaje)
        vista.nivel.mostrar(nivel?.nombre)
        if (nivel != null) vista.nivel.setTextColor(requireContext().getColor(nivel.color))
        vista.consejo.mostrar(nivel?.consejo ?: confiabilidad.aviso)
    }
}
