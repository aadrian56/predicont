package predicont.espoch.pantallas.sesion

import android.os.Bundle
import android.view.View
import androidx.core.view.WindowCompat
import androidx.core.view.WindowInsetsCompat
import androidx.core.view.isInvisible
import androidx.core.widget.doAfterTextChanged
import androidx.fragment.app.Fragment
import androidx.fragment.app.activityViewModels
import androidx.navigation.fragment.findNavController
import predicont.espoch.R
import predicont.espoch.databinding.FormularioInicioSesionBinding
import predicont.espoch.databinding.FragmentAccesoBinding
import predicont.espoch.pantallas.comun.Lamina
import predicont.espoch.pantallas.comun.mostrar
import predicont.espoch.pantallas.comun.mostrarError

/** Las láminas arriba y, en el cuadro que sube con el teclado, el usuario y la contraseña. */
class InicioSesionFragment : Fragment(R.layout.fragment_acceso) {

    private val viewModel: AccesoViewModel by activityViewModels { AccesoViewModel.Fabrica }

    private val laminas = listOf(
        Lamina(R.drawable.lamina_vender, R.string.lamina_vender_titulo, R.string.lamina_vender_texto),
        Lamina(R.drawable.lamina_dinero, R.string.lamina_dinero_titulo, R.string.lamina_dinero_texto),
        Lamina(R.drawable.lamina_meses, R.string.lamina_meses_titulo, R.string.lamina_meses_texto),
        Lamina(R.drawable.lamina_confianza, R.string.lamina_confianza_titulo, R.string.lamina_confianza_texto),
    )

    override fun onViewCreated(view: View, savedInstanceState: Bundle?) {
        super.onViewCreated(view, savedInstanceState)
        val vista = FragmentAccesoBinding.bind(view)
        val formulario = FormularioInicioSesionBinding.inflate(layoutInflater, vista.formulario, true)

        vista.laminas.mostrar(laminas)
        vista.botonPrincipal.setText(R.string.inicio_boton)
        vista.textoAyuda.setText(R.string.inicio_ayuda)

        // Lo escrito se guarda en el ViewModel. Al corregir un campo se quita su error.
        formulario.usuario.setText(viewModel.usuario)
        formulario.usuario.doAfterTextChanged {
            viewModel.usuario = it.toString()
            formulario.campoUsuario.mostrarError(null)
        }
        formulario.clave.setText(viewModel.clave)
        formulario.clave.doAfterTextChanged {
            viewModel.clave = it.toString()
            formulario.campoClave.mostrarError(null)
        }

        vista.botonPrincipal.setOnClickListener {
            cerrarTeclado(view)
            viewModel.entrar()
        }

        viewModel.estado.observe(viewLifecycleOwner) { estado ->
            if (estado.claveTemporal) {
                viewModel.alAbrirCrearClave()
                findNavController().navigate(R.id.crear_clave)
                return@observe
            }
            formulario.campoUsuario.mostrarError(estado.errorUsuario)
            formulario.campoClave.mostrarError(estado.errorClave)
            vista.mensaje.mostrar(estado.mensaje)
            // Si no entra todo el cuadro, baja hasta el mensaje.
            if (estado.mensaje != null) {
                vista.desplazable.post { vista.desplazable.smoothScrollTo(0, vista.mensaje.bottom) }
            }
            vista.progreso.isInvisible = !estado.enviando
            vista.botonPrincipal.isEnabled = !estado.enviando
        }
    }
}

/** También la usa "Crea tu contraseña". */
internal fun Fragment.cerrarTeclado(vista: View) =
    WindowCompat.getInsetsController(requireActivity().window, vista).hide(WindowInsetsCompat.Type.ime())
