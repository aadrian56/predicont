package predicont.espoch.pantallas.detalle

import android.graphics.Color
import android.graphics.drawable.GradientDrawable
import android.os.Bundle
import android.view.View
import android.view.ViewGroup
import android.widget.LinearLayout
import androidx.appcompat.content.res.AppCompatResources
import androidx.core.graphics.ColorUtils
import androidx.core.view.isVisible
import androidx.fragment.app.Fragment
import androidx.fragment.app.viewModels
import androidx.recyclerview.widget.LinearLayoutManager
import kotlin.math.sign
import predicont.espoch.R
import predicont.espoch.databinding.FragmentDetalleBinding
import predicont.espoch.databinding.ItemCategoriaBinding
import predicont.espoch.databinding.ItemLeyendaBinding
import predicont.espoch.databinding.ItemProductoBinding
import predicont.espoch.datos.remoto.DatosEmpresa
import predicont.espoch.pantallas.comun.colorCategoria
import predicont.espoch.pantallas.comun.leer
import predicont.espoch.pantallas.comun.mostrar
import predicont.espoch.pantallas.empresas.EmpresaViewModel
import predicont.espoch.pantallas.empresas.empresaViewModel

/** La pestaña "Por mes", o como se llame el periodo de la empresa: qué se vende en cada uno. */
class DetalleFragment : Fragment(R.layout.fragment_detalle) {

    private val abierta: EmpresaViewModel by empresaViewModel()

    /** Está en la empresa abierta y no en la pestaña: así el periodo elegido se conserva al cambiar de pestaña. */
    private val viewModel: DetalleViewModel by viewModels({ requireParentFragment().requireParentFragment() })

    /** El periodo que ya se puso a la vista. Al tocar una barra no hace falta mover las demás. */
    private var aLaVista: Int? = null

    /** Los nombres que están escritos arriba de las barras. */
    private var leyenda = emptyList<String?>()

    override fun onViewCreated(view: View, savedInstanceState: Bundle?) {
        super.onViewCreated(view, savedInstanceState)
        val vista = FragmentDetalleBinding.bind(view)
        aLaVista = null
        leyenda = emptyList()

        val tipo = abierta.empresa.tipoPeriodo
        vista.pregunta.setText(pregunta(tipo))
        vista.indicacion.setText(indicacion(tipo))

        val grupos = Grupos(requireContext())
        val adaptador = ColumnasAdapter {
            aLaVista = it.numero
            viewModel.elegir(it.numero)
        }
        vista.columnas.addItemDecoration(grupos)
        vista.columnas.itemAnimator = null // Al elegir otra barra, la lista no parpadea.
        vista.columnas.adapter = adaptador

        // Se muestra otra vez cuando llegan los datos y cuando se elige un periodo.
        abierta.estado.observe(viewLifecycleOwner) { mostrar(vista, grupos, adaptador) }
        viewModel.elegido.observe(viewLifecycleOwner) { mostrar(vista, grupos, adaptador) }
    }

    /** Sin los dos datos no se dibuja nada: la carga y los errores los muestra EmpresaFragment. */
    private fun mostrar(vista: FragmentDetalleBinding, grupos: Grupos, adaptador: ColumnasAdapter) {
        val estado = abierta.estado.value
        val datos = estado?.datos
        val presupuesto = estado?.presupuesto
        vista.contenido.isVisible = datos != null && presupuesto != null
        if (datos == null || presupuesto == null) return

        val columnas = columnas(datos, presupuesto)
        val elegida = elegida(columnas, viewModel.elegido.value)
        mostrarLeyenda(vista, datos)
        mostrarColumnas(vista, grupos, adaptador, columnas, elegida)
        mostrarDetalle(vista, detalle(abierta.empresa, datos, presupuesto, elegida.numero))
    }

    private fun mostrarLeyenda(vista: FragmentDetalleBinding, datos: DatosEmpresa) {
        val nombres = leyenda(datos)
        if (nombres == leyenda) return
        leyenda = nombres

        vista.ordenLeyenda.referencedIds.forEach { id -> vista.leyenda.removeView(vista.leyenda.findViewById(id)) }
        val lado = (LADO_COLOR * resources.displayMetrics.density).toInt()
        vista.ordenLeyenda.referencedIds = nombres.mapIndexed { posicion, nombre ->
            val texto = ItemLeyendaBinding.inflate(layoutInflater, vista.leyenda, false).root
            texto.id = View.generateViewId()
            texto.text = nombre ?: getString(R.string.detalle_otras)
            val color = AppCompatResources.getDrawable(requireContext(), R.drawable.cuadro_leyenda)?.mutate()
            (color as? GradientDrawable)?.setColor(requireContext().colorCategoria(posicion))
            color?.setBounds(0, 0, lado, lado)
            texto.setCompoundDrawablesRelative(color, null, null, null)
            vista.leyenda.addView(texto)
            texto.id
        }.toIntArray()
    }

    private fun mostrarColumnas(
        vista: FragmentDetalleBinding,
        grupos: Grupos,
        adaptador: ColumnasAdapter,
        columnas: List<Columna>,
        elegida: Columna,
    ) {
        val margenes = MARGENES * resources.displayMetrics.density
        val ancho = grupos.medir(columnas, requireContext(), resources.displayMetrics.widthPixels - margenes.toInt())
        val mayor = columnas.maxOf { it.unidades }
        val unidad = abierta.empresa.unidadMedida

        adaptador.submitList(columnas.map { ColumnaVisible(it, it == elegida, mayor, ancho, unidad) }) {
            vista.columnas.invalidateItemDecorations()
            if (aLaVista != elegida.numero) {
                aLaVista = elegida.numero
                // Queda a la vista también el anterior: al abrir, el último vendido.
                val lugar = columnas.indexOf(elegida)
                (vista.columnas.layoutManager as LinearLayoutManager)
                    .scrollToPositionWithOffset(lugar, if (lugar > 0) grupos.antesDelElegido else 0)
            }
        }
    }

    private fun mostrarDetalle(vista: FragmentDetalleBinding, detalle: DetallePeriodo) {
        vista.periodo.text = detalle.etiqueta
        vista.estado.setText(if (detalle.porVender) R.string.detalle_por_vender else R.string.detalle_ya_vendido)
        vista.estado.backgroundTintList = requireContext()
            .getColorStateList(if (detalle.porVender) R.color.amarillo else R.color.sin_proyeccion_fondo)
        vista.unidades.text = detalle.unidades
        vista.diferencia.mostrar(detalle.diferencia)
        vista.ventasBrutas.mostrar(detalle.ventasBrutas)
        vista.descuento.mostrar(detalle.descuento)
        vista.aviso.mostrar(detalle.aviso)
        vista.sinDinero.isVisible = !detalle.porVender

        vista.categorias.isVisible = detalle.categorias.isNotEmpty()
        vista.categorias.removeAllViews()
        for (fila in detalle.categorias) {
            mostrarCategoria(ItemCategoriaBinding.inflate(layoutInflater, vista.categorias, true), fila)
        }
    }

    private fun mostrarCategoria(vista: ItemCategoriaBinding, fila: FilaCategoria) {
        val color = requireContext().colorCategoria(fila.posicion)
        (vista.parte.background.mutate() as GradientDrawable).setColor(color)
        vista.parte.text = fila.parte
        vista.parte.setTextColor(letraSobre(color))

        vista.nombre.text = fila.nombre
        vista.masDinero.isVisible = fila.masDinero
        vista.unidades.text = fila.unidades
        vista.diferencia.mostrar(fila.diferencia)
        vista.ventasBrutas.text = fila.ventasBrutas
        vista.ventasBrutas.isVisible = fila.ventasBrutas != null
        vista.descuento.mostrar(fila.descuento)

        vista.recuadroProductos.isVisible = fila.productos.isNotEmpty()
        vista.barraProductos.isVisible = fila.productos.any { it.peso > 0 }
        vista.barraProductos.clipToOutline = true // Sus partes se recortan con las esquinas del fondo.
        for (producto in fila.productos) {
            if (producto.peso > 0) {
                val parte = View(requireContext()).apply { setBackgroundColor(color) }
                vista.barraProductos.addView(
                    parte,
                    LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.MATCH_PARENT, producto.peso.toFloat()),
                )
            }
            mostrarProducto(ItemProductoBinding.inflate(layoutInflater, vista.productos, true), producto)
        }
    }

    private fun mostrarProducto(vista: ItemProductoBinding, fila: FilaProducto) {
        vista.nombre.text = fila.nombre
        vista.parte.text = fila.parte
        vista.unidades.text = fila.unidades
        vista.ventasBrutas.text = fila.ventasBrutas
        vista.ventasBrutas.isVisible = fila.ventasBrutas != null

        val diferencia = fila.diferencia
        vista.diferencia.mostrar(diferencia?.let(::corta))
        if (diferencia == null) return
        vista.diferencia.contentDescription = requireContext().leer(diferencia.texto)
        val color = when (diferencia.cantidad.sign) {
            1 -> R.color.exito
            -1 -> R.color.error
            else -> R.color.texto_ayuda
        }
        vista.diferencia.setTextColor(requireContext().getColor(color))
    }

    /** Blanco o negro, el que mejor se lea sobre el color de la categoría. */
    private fun letraSobre(fondo: Int): Int {
        val oscura = requireContext().getColor(R.color.grafito)
        val contraste = ColorUtils.calculateContrast(oscura, fondo)
        return if (contraste >= ColorUtils.calculateContrast(Color.WHITE, fondo)) oscura else Color.WHITE
    }

    private companion object {
        /** Lo que mide el cuadro de color de un nombre, en dp. */
        const val LADO_COLOR = 13

        /** Lo que hay a los lados de las barras, en dp: el margen de la pestaña y el del recuadro. */
        const val MARGENES = 2 * (20 + 8)
    }
}
