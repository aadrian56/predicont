package predicont.espoch.pantallas.confiabilidad

import android.graphics.drawable.GradientDrawable
import android.os.Bundle
import android.view.View
import androidx.core.view.isVisible
import androidx.fragment.app.Fragment
import androidx.recyclerview.widget.LinearLayoutManager
import predicont.espoch.R
import predicont.espoch.databinding.FilaCalculoBinding
import predicont.espoch.databinding.FragmentConfiabilidadBinding
import predicont.espoch.databinding.ItemNivelBinding
import predicont.espoch.databinding.ItemRazonBinding
import predicont.espoch.datos.remoto.PeriodoTendencia
import predicont.espoch.datos.remoto.Proyeccion
import predicont.espoch.pantallas.comun.leer
import predicont.espoch.pantallas.comun.mostrar
import predicont.espoch.pantallas.empresas.EmpresaViewModel
import predicont.espoch.pantallas.empresas.empresaViewModel

/** La pestaña "Confiabilidad": qué tan segura es la proyección y por qué. */
class ConfiabilidadFragment : Fragment(R.layout.fragment_confiabilidad) {

    private val abierta: EmpresaViewModel by empresaViewModel()

    /** El número del periodo que se tocó. En `null`, el que más se alejó: así empieza cada vez que se entra. */
    private var tocado: Int? = null

    /** Si ya se deslizaron las barras hasta el elegido. Solo se hace al abrir, para no moverlas al tocar otra. */
    private var yaSeUbico = false

    override fun onViewCreated(view: View, savedInstanceState: Bundle?) {
        super.onViewCreated(view, savedInstanceState)
        val vista = FragmentConfiabilidadBinding.bind(view)
        tocado = null
        yaSeUbico = false
        val linea = LineaTendencia(requireContext())
        vista.barras.addItemDecoration(linea)
        vista.barras.adapter = BarrasAdapter { periodo ->
            tocado = periodo.numero
            abierta.estado.value?.proyeccion?.let { mostrarBarras(vista, linea, it.tendencia) }
        }
        vista.barras.itemAnimator = null // Al elegir otra barra, la lista no parpadea.

        mostrarNiveles(vista)

        // Sin la proyección no se dibuja nada: la carga y los errores los muestra EmpresaFragment.
        abierta.estado.observe(viewLifecycleOwner) { estado ->
            val proyeccion = estado.proyeccion
            vista.contenido.isVisible = proyeccion != null
            if (proyeccion != null) mostrar(vista, linea, proyeccion)
        }
    }

    private fun mostrar(vista: FragmentConfiabilidadBinding, linea: LineaTendencia, proyeccion: Proyeccion) {
        val confiabilidad = confiabilidad(abierta.empresa.tipoPeriodo, proyeccion)

        vista.porQue.isVisible = confiabilidad.porQue != null
        vista.porQueTitulo.mostrar(confiabilidad.porQue)
        if (confiabilidad.porQue != null) mostrarBarras(vista, linea, proyeccion.tendencia)
        mostrarRazones(vista, confiabilidad.razones)
        // El cálculo se ve siempre: sin R², los demás valores siguen valiendo.
        mostrarCalculo(vista, calculo(proyeccion))
        mostrarMedidor(vista, proyeccion, confiabilidad)
    }

    private fun mostrarMedidor(
        vista: FragmentConfiabilidadBinding,
        proyeccion: Proyeccion,
        confiabilidad: Confiabilidad,
    ) {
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

    /** Las barras, la línea y, arriba, la comparación del periodo elegido. Sin periodos vendidos, no se ve nada. */
    private fun mostrarBarras(
        vista: FragmentConfiabilidadBinding,
        linea: LineaTendencia,
        tendencia: List<PeriodoTendencia>,
    ) {
        val elegido = tendencia.find { it.numero == tocado } ?: masAlejado(tendencia)
        vista.cuadroBarras.isVisible = elegido != null
        if (elegido == null) return
        mostrarComparacion(vista, comparacion(elegido, abierta.empresa.unidadMedida))

        val margenes = MARGENES * resources.displayMetrics.density
        val disponible = resources.displayMetrics.widthPixels - margenes.toInt()
        val ancho = BarrasAdapter.ancho(tendencia, requireContext(), disponible)
        val escala = escala(tendencia)
        linea.medir(tendencia, escala, ancho)
        val barras = tendencia.map { BarraVisible(it, it == elegido, escala, ancho, abierta.empresa.unidadMedida) }
        (vista.barras.adapter as BarrasAdapter).submitList(barras) {
            vista.barras.invalidateItemDecorations()
            if (yaSeUbico) return@submitList
            yaSeUbico = true
            // Queda al centro, con los de antes y los de después a la vista.
            (vista.barras.layoutManager as LinearLayoutManager)
                .scrollToPositionWithOffset(tendencia.indexOf(elegido), (disponible - ancho) / 2)
        }
    }

    private fun mostrarComparacion(vista: FragmentConfiabilidadBinding, comparacion: Comparacion) {
        val contexto = requireContext()
        vista.vendido.text = contexto.leer(comparacion.vendido)
        vista.marcaba.text = contexto.leer(comparacion.tendencia)
        vista.diferencia.text = contexto.leer(comparacion.diferencia)
        // Los mismos colores que en "Gráficos" y en la pestaña del detalle: si es igual, no sube ni baja.
        val (letra, fondo) = when (comparacion.sube) {
            true -> R.color.exito to R.color.exito_fondo
            false -> R.color.error to R.color.error_fondo
            null -> R.color.texto_ayuda to R.color.gris_claro
        }
        vista.diferencia.setTextColor(contexto.getColor(letra))
        vista.diferencia.backgroundTintList = contexto.getColorStateList(fondo)
    }

    private fun mostrarRazones(vista: FragmentConfiabilidadBinding, razones: List<Razon>) {
        vista.razones.isVisible = razones.isNotEmpty()
        vista.razones.removeAllViews()
        for (razon in razones) {
            val fila = ItemRazonBinding.inflate(layoutInflater, vista.razones, true)
            fila.signo.setImageResource(
                when (razon.signo) {
                    Signo.VISTO -> R.drawable.signo_visto
                    Signo.NEUTRO -> R.drawable.signo_neutro
                    Signo.AVISO -> R.drawable.signo_aviso
                },
            )
            fila.titulo.mostrar(razon.titulo)
            fila.detalle.mostrar(razon.detalle)
        }
    }

    /** "¿Qué significa cada nivel?". No depende de la proyección, así que se llena una sola vez. */
    private fun mostrarNiveles(vista: FragmentConfiabilidadBinding) {
        for (significado in queSignifica(abierta.empresa.tipoPeriodo)) {
            val fila = ItemNivelBinding.inflate(layoutInflater, vista.niveles, true)
            (fila.color.background.mutate() as GradientDrawable)
                .setColor(requireContext().getColor(significado.nivel.color))
            fila.titulo.mostrar(significado.titulo)
            fila.detalle.mostrar(significado.detalle)
        }
    }

    private fun mostrarCalculo(vista: FragmentConfiabilidadBinding, calculo: Calculo) = with(vista.calculo) {
        queEsR2.mostrar(calculo.queEsR2)
        r2.mostrar(calculo.r2)
        ecuacion.text = calculo.ecuacion
        sumas.removeAllViews()
        for (suma in calculo.sumas) {
            val fila = FilaCalculoBinding.inflate(layoutInflater, sumas, true)
            fila.nombre.mostrar(suma.nombre)
            fila.valor.text = suma.valor
        }
        b.mostrar(calculo.b)
        a.mostrar(calculo.a)
    }

    private companion object {
        /** Lo que ocupan a los lados de las barras los márgenes de la pantalla y del recuadro, en dp. */
        const val MARGENES = 56
    }
}
