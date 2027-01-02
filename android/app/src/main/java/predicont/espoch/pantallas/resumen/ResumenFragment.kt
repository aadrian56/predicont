package predicont.espoch.pantallas.resumen

import android.graphics.Typeface
import android.os.Bundle
import android.text.SpannableStringBuilder
import android.text.TextPaint
import android.text.style.ForegroundColorSpan
import android.text.style.MetricAffectingSpan
import android.view.View
import android.widget.LinearLayout
import androidx.core.content.res.ResourcesCompat
import androidx.core.text.buildSpannedString
import androidx.core.text.inSpans
import androidx.core.text.scale
import androidx.core.view.isVisible
import androidx.core.view.updateLayoutParams
import androidx.fragment.app.Fragment
import predicont.espoch.R
import predicont.espoch.databinding.FragmentResumenBinding
import predicont.espoch.pantallas.comun.Barra
import predicont.espoch.pantallas.comun.EstiloFlecha
import predicont.espoch.pantallas.comun.conMonedaChica
import predicont.espoch.pantallas.comun.mostrar
import predicont.espoch.pantallas.empresas.EmpresaViewModel
import predicont.espoch.pantallas.empresas.empresaViewModel

/** La pestaña "Resumen": cuánto se espera vender, cuánto en cada periodo y cómo se cobrará. */
class ResumenFragment : Fragment(R.layout.fragment_resumen) {

    private val viewModel: EmpresaViewModel by empresaViewModel()

    override fun onViewCreated(view: View, savedInstanceState: Bundle?) {
        super.onViewCreated(view, savedInstanceState)
        val vista = FragmentResumenBinding.bind(view)
        vista.barraCobro.clipToOutline = true // Sus partes se recortan con las esquinas del fondo.

        viewModel.estado.observe(viewLifecycleOwner) { estado ->
            val resumen = estado.resumen
            vista.contenido.isVisible = resumen != null
            if (resumen != null) {
                mostrar(vista, TextosResumen(viewModel.empresa, resumen, estado.presupuesto, estado.cargando))
            }
        }
    }

    private fun mostrar(vista: FragmentResumenBinding, textos: TextosResumen) {
        vista.pendiente.mostrar(textos.pendiente)
        vista.falta.mostrar(textos.falta)

        vista.frase.mostrar(textos.frase)
        vista.total.text = conMonedaChica(textos.total, PARTE_MONEDA)
        vista.crecimiento.mostrar(textos.crecimiento, EstiloFlecha.PANEL)

        vista.pregunta.setText(textos.pregunta)
        vista.explicacion.mostrar(textos.explicacion)
        vista.barras.mostrar(textos.barras.map(::barra))
        vista.barras.contentDescription = textos.descripcionBarras

        ajustar(vista.parteContado, textos.contado)
        ajustar(vista.parteCredito, textos.credito)
        vista.porcentajeContado.text = textos.contado.porcentaje
        vista.montoContado.text = textos.contado.monto
        vista.porcentajeCredito.text = textos.credito.porcentaje
        vista.montoCredito.text = textos.credito.monto

        vista.categoriaLider.text = textos.categoriaLider
        vista.precioPromedio.text = textos.precioPromedio
        vista.ventasBrutas.text = textos.ventasBrutas
        vista.nombreDescuentos.mostrar(textos.nombreDescuentos)
        vista.descuentos.text = textos.descuentos
    }

    /** El monto y el periodo van en seminegrita; las unidades, con la letra común de BarrasView y más chica. */
    private fun barra(textos: TextosBarra) = Barra(
        valor = textos.valor,
        abajo = textos.abajo.map { forma ->
            buildSpannedString {
                resaltar(forma.periodo)
                append("\n")
                scale(PARTE_UNIDADES) { append(forma.unidades) }
            }
        },
        arriba = buildSpannedString { resaltar(textos.arriba) },
    )

    private fun SpannableStringBuilder.resaltar(texto: String) {
        val letra = ResourcesCompat.getFont(requireContext(), R.font.bricolage_seminegrita)
        val color = requireContext().getColor(R.color.texto)
        inSpans(LetraSpan(letra), ForegroundColorSpan(color)) { append(texto) }
    }

    /** Cada parte de la barra mide lo que dice su porcentaje. La de 0 %, o la que no se conoce, no se ve. */
    private fun ajustar(parte: View, cobro: Cobro) {
        val porcentaje = cobro.parte?.toFloat() ?: 0f
        parte.isVisible = porcentaje > 0
        parte.updateLayoutParams<LinearLayout.LayoutParams> { weight = porcentaje }
    }

    /** Cambia la letra de una parte del texto. El TypefaceSpan de Android lo hace recién desde Android 9. */
    private class LetraSpan(private val letra: Typeface?) : MetricAffectingSpan() {
        override fun updateDrawState(pintura: TextPaint) = updateMeasureState(pintura)

        override fun updateMeasureState(pintura: TextPaint) {
            pintura.typeface = letra
        }
    }

    private companion object {
        /** En la maqueta, el total mide 38 y la moneda, 18. */
        const val PARTE_MONEDA = 18 / 38f

        /** Las unidades miden 14, y el periodo que tienen encima, 15. */
        const val PARTE_UNIDADES = 14 / 15f
    }
}
