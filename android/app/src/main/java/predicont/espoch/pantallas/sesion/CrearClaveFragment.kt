package predicont.espoch.pantallas.sesion

import android.graphics.Rect
import android.os.Bundle
import android.view.View
import android.widget.TextView
import androidx.activity.addCallback
import androidx.appcompat.content.res.AppCompatResources
import androidx.core.content.ContextCompat
import androidx.core.view.isInvisible
import androidx.core.view.isVisible
import androidx.core.widget.doAfterTextChanged
import androidx.fragment.app.Fragment
import androidx.fragment.app.activityViewModels
import androidx.fragment.app.viewModels
import androidx.navigation.fragment.findNavController
import predicont.espoch.R
import predicont.espoch.databinding.FormularioCrearClaveBinding
import predicont.espoch.databinding.FragmentAccesoBinding
import predicont.espoch.pantallas.comun.Lamina
import predicont.espoch.pantallas.comun.mostrar
import predicont.espoch.pantallas.comun.mostrarError

/** Con una contraseña temporal no se entra: aquí la persona crea la suya y pasa a "Mis empresas". */
class CrearClaveFragment : Fragment(R.layout.fragment_acceso) {

    /** Tiene el usuario y la contraseña temporal que se escribieron en el inicio de sesión. */
    private val acceso: AccesoViewModel by activityViewModels { AccesoViewModel.Fabrica }
    private val viewModel: CrearClaveViewModel by viewModels { CrearClaveViewModel.Fabrica }

    private val laminas = listOf(
        Lamina(R.drawable.consejo_larga, R.string.consejo_larga_titulo, R.string.consejo_larga_texto),
        Lamina(R.drawable.consejo_mezcla, R.string.consejo_mezcla_titulo, R.string.consejo_mezcla_texto),
        Lamina(R.drawable.consejo_datos, R.string.consejo_datos_titulo, R.string.consejo_datos_texto),
        Lamina(R.drawable.consejo_tuya, R.string.consejo_tuya_titulo, R.string.consejo_tuya_texto),
    )

    override fun onViewCreated(view: View, savedInstanceState: Bundle?) {
        super.onViewCreated(view, savedInstanceState)
        val vista = FragmentAccesoBinding.bind(view)
        val formulario = FormularioCrearClaveBinding.inflate(layoutInflater, vista.formulario, true)

        vista.laminas.mostrar(laminas)
        vista.botonPrincipal.setText(R.string.clave_boton)
        vista.textoAyuda.isVisible = false

        formulario.nueva.setText(viewModel.nueva)
        formulario.repetida.setText(viewModel.repetida)
        for (campo in listOf(formulario.nueva, formulario.repetida)) {
            campo.doAfterTextChanged {
                viewModel.escribir(formulario.nueva.text.toString(), formulario.repetida.text.toString())
            }
        }
        vista.botonPrincipal.setOnClickListener {
            cerrarTeclado(view)
            viewModel.guardar(acceso.usuario, acceso.clave)
        }
        // Mientras se envía, el atrás no hace nada: la contraseña ya pudo haber cambiado en el servidor.
        val sinAtras = requireActivity().onBackPressedDispatcher.addCallback(viewLifecycleOwner, enabled = false) {}

        val reglas = mapOf(
            ReglaClave.LARGO to (formulario.reglaLargo.root to R.string.regla_largo),
            ReglaClave.NO_SOLO_NUMEROS to (formulario.reglaNumeros.root to R.string.regla_numeros),
            ReglaClave.IGUALES to (formulario.reglaIguales.root to R.string.regla_iguales),
        )

        viewModel.estado.observe(viewLifecycleOwner) { estado ->
            if (estado.volverCon != null) {
                acceso.volverAlInicio(estado.volverCon)
                findNavController().popBackStack()
                return@observe
            }
            for ((regla, dondeYTexto) in reglas) {
                val (donde, texto) = dondeYTexto
                mostrarRegla(donde, texto, cumplida = regla in estado.cumplidas, resaltar = estado.resaltarFaltan)
            }
            formulario.campoNueva.mostrarError(estado.errorNueva)
            vista.mensaje.mostrar(estado.mensaje)
            vista.progreso.isInvisible = !estado.enviando
            vista.botonPrincipal.isEnabled = !estado.enviando
            sinAtras.isEnabled = estado.enviando

            // Si no entra todo el cuadro, se mueve hasta lo que hay que corregir.
            when {
                estado.errorNueva != null -> dejarALaVista(formulario.campoNueva)
                estado.mensaje != null -> dejarALaVista(vista.mensaje)
                estado.resaltarFaltan -> dejarALaVista(formulario.reglas)
            }
        }
    }

    /** El color no es la única señal: también cambia el signo, y el lector de pantalla dice cómo está. */
    private fun mostrarRegla(donde: TextView, texto: Int, cumplida: Boolean, resaltar: Boolean) {
        val (signo, color, situacion) = when {
            cumplida -> Triple(R.drawable.signo_visto, R.color.texto, R.string.regla_cumplida)
            resaltar -> Triple(R.drawable.signo_aviso, R.color.error, R.string.regla_falta)
            else -> Triple(R.drawable.regla_pendiente, R.color.texto_ayuda, R.string.regla_por_cumplir)
        }
        donde.setText(texto)
        donde.setTextColor(ContextCompat.getColor(donde.context, color))
        val lado = resources.getDimensionPixelSize(R.dimen.clave_signo)
        val dibujo = AppCompatResources.getDrawable(donde.context, signo)?.apply { setBounds(0, 0, lado, lado) }
        donde.setCompoundDrawablesRelative(dibujo, null, null, null)
        donde.contentDescription = getString(R.string.regla_leida, getString(texto), getString(situacion))
    }

    private fun dejarALaVista(que: View) {
        que.post { que.requestRectangleOnScreen(Rect(0, 0, que.width, que.height)) }
    }
}
