package predicont.espoch.pantallas.graficos

import android.os.Bundle
import android.text.SpannableString
import android.text.Spanned
import android.text.style.RelativeSizeSpan
import android.view.View
import android.view.ViewGroup
import android.widget.TextView
import androidx.annotation.StringRes
import androidx.core.view.children
import androidx.core.view.isInvisible
import androidx.core.view.isVisible
import androidx.fragment.app.Fragment
import androidx.fragment.app.viewModels
import predicont.espoch.R
import predicont.espoch.databinding.BotonGraficoBinding
import predicont.espoch.databinding.FragmentGraficosBinding
import predicont.espoch.databinding.VistaCuentaBinding
import predicont.espoch.datos.remoto.DatosEmpresa
import predicont.espoch.datos.remoto.Presupuesto
import predicont.espoch.pantallas.comun.entero
import predicont.espoch.pantallas.comun.mostrar
import predicont.espoch.pantallas.comun.unidades
import predicont.espoch.pantallas.empresas.EmpresaViewModel
import predicont.espoch.pantallas.empresas.empresaViewModel

/**
 * La pestaña "Gráficos": lo que ya se vendió y lo que está por vender. Los botones de arriba eligen qué se ve
 * en toda la pantalla.
 */
class GraficosFragment : Fragment(R.layout.fragment_graficos) {

    private val abierta: EmpresaViewModel by empresaViewModel()

    /** Está en la empresa abierta y no en la pestaña: así lo elegido se conserva al cambiar de pestaña. */
    private val viewModel: GraficosViewModel by viewModels({ requireParentFragment().requireParentFragment() })

    override fun onViewCreated(view: View, savedInstanceState: Bundle?) {
        super.onViewCreated(view, savedInstanceState)
        val vista = FragmentGraficosBinding.bind(view)
        vista.grafico.alElegir = viewModel::elegirPeriodo

        // Se muestra otra vez cuando llegan los datos y cuando se elige algo.
        abierta.estado.observe(viewLifecycleOwner) { mostrar(vista) }
        viewModel.seleccion.observe(viewLifecycleOwner) { mostrar(vista) }
    }

    /** Sin los dos datos no se dibuja nada: la carga y los errores los muestra EmpresaFragment. */
    private fun mostrar(vista: FragmentGraficosBinding) {
        val estado = abierta.estado.value
        val datos = estado?.datos
        val presupuesto = estado?.presupuesto
        val hayDatos = datos != null && presupuesto != null
        vista.botones.isVisible = hayDatos
        vista.linea.isVisible = hayDatos
        vista.contenido.isVisible = hayDatos
        if (datos == null || presupuesto == null) return

        val seleccion = checkNotNull(viewModel.seleccion.value).vigente(datos, presupuesto)
        mostrarBotones(vista, datos, seleccion)
        mostrarTendencia(vista, datos, presupuesto, seleccion)
        mostrarCuenta(vista.cuenta, cuenta(abierta.empresa, datos, presupuesto, estado.proyeccion, seleccion))
    }

    private fun mostrarBotones(vista: FragmentGraficosBinding, datos: DatosEmpresa, seleccion: Seleccion) {
        val categorias = datos.categorias.map { Opcion(it.id, it.nombre) }
        llenar(vista.categorias, R.string.graficos_todo, categorias, seleccion.categoriaId) { id ->
            viewModel.elegirCategoria(id)
            vista.filaProductos.scrollTo(0, 0)
        }

        val productos = datos.categorias.find { it.id == seleccion.categoriaId }?.productos.orEmpty()
        vista.filaProductos.isVisible = productos.isNotEmpty()
        llenar(
            vista.productos,
            R.string.graficos_todos,
            productos.map { Opcion(it.id, it.nombre) },
            seleccion.productoId,
            viewModel::elegirProducto,
        )
    }

    /** Una categoría o un producto. Sin [id], todos. */
    private class Opcion(val id: Long?, val nombre: String)

    /** Pone un botón por opción, con el de todos primero. Los que ya están se usan otra vez, para que no parpadeen. */
    private fun llenar(
        fila: ViewGroup,
        @StringRes todos: Int,
        opciones: List<Opcion>,
        elegida: Long?,
        alTocar: (Long?) -> Unit,
    ) {
        val botones = listOf(Opcion(null, getString(todos))) + opciones
        while (fila.childCount < botones.size) BotonGraficoBinding.inflate(layoutInflater, fila, true)
        if (fila.childCount > botones.size) fila.removeViews(botones.size, fila.childCount - botones.size)

        for ((boton, opcion) in fila.children.zip(botones.asSequence())) {
            (boton as TextView).text = opcion.nombre
            boton.isSelected = opcion.id == elegida
            boton.setOnClickListener { alTocar(opcion.id) }
        }
    }

    private fun mostrarTendencia(
        vista: FragmentGraficosBinding,
        datos: DatosEmpresa,
        presupuesto: Presupuesto,
        seleccion: Seleccion,
    ) {
        vista.pregunta.mostrar(pregunta(datos, seleccion))

        // Sin reparto, la tendencia de "Todo" se ve igual: la API sí entrega el total de cada periodo.
        val motivo = motivoSinReparto(presupuesto, seleccion)
        vista.sinReparto.mostrar(motivo)
        vista.tendencia.isVisible = motivo == null || seleccion.categoriaId == null

        val tendencia = tendencia(datos, presupuesto, seleccion)
        vista.unidades.text = conUnidad(tendencia.elegido.unidades)
        vista.frase.mostrar(tendencia.frase)
        vista.diferencia.mostrar(tendencia.diferencia)
        // Conserva su lugar aunque no haya, para que el gráfico no se mueva al pasar de un periodo a otro.
        if (tendencia.diferencia == null) vista.diferencia.isInvisible = true
        vista.grafico.mostrar(tendencia)
    }

    /** Llena "Ver cómo se calculó". No se ve hasta que llegue su plegable (TI-24.1). */
    private fun mostrarCuenta(vista: VistaCuentaBinding, cuenta: Cuenta?) {
        vista.parteTitulo.mostrar(cuenta?.parte?.titulo)
        vista.parteValor.mostrar(cuenta?.parte?.valor)
        vista.parteNota.mostrar(cuenta?.parte?.nota)
        vista.periodoTitulo.mostrar(cuenta?.periodo?.titulo)
        vista.periodoValor.mostrar(cuenta?.periodo?.valor)
        vista.periodoNota.mostrar(cuenta?.periodo?.nota)
        vista.vendido.mostrar(cuenta?.vendido)
    }

    /** "2 500 cajas", con la unidad en letra más chica. */
    private fun conUnidad(cantidad: Long?): CharSequence {
        val texto = SpannableString(unidades(cantidad, abierta.empresa.unidadMedida))
        if (cantidad != null) {
            val desde = entero(cantidad).length
            texto.setSpan(RelativeSizeSpan(PARTE_UNIDAD), desde, texto.length, Spanned.SPAN_INCLUSIVE_EXCLUSIVE)
        }
        return texto
    }

    private companion object {
        /** En la maqueta, el número mide 32 y la unidad, 17. */
        const val PARTE_UNIDAD = 0.53f
    }
}
