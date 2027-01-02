package predicont.espoch.pantallas.graficos

import android.graphics.Rect
import android.graphics.drawable.GradientDrawable
import android.os.Bundle
import android.text.SpannableString
import android.text.Spanned
import android.text.style.RelativeSizeSpan
import android.view.View
import android.view.ViewGroup
import android.widget.TextView
import androidx.annotation.StringRes
import androidx.core.view.children
import androidx.core.view.doOnPreDraw
import androidx.core.view.isInvisible
import androidx.core.view.isVisible
import androidx.fragment.app.Fragment
import androidx.fragment.app.viewModels
import predicont.espoch.R
import predicont.espoch.databinding.BotonGraficoBinding
import predicont.espoch.databinding.FilaCirculoBinding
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
 * La pestaña "Gráficos": lo que ya se vendió, lo que está por vender y qué parte es cada categoría. Se elige con los
 * botones de arriba, en el círculo o en su lista, y cambia toda la pantalla.
 */
class GraficosFragment : Fragment(R.layout.fragment_graficos) {

    private val abierta: EmpresaViewModel by empresaViewModel()

    /** Está en la empresa abierta y no en la pestaña: así lo elegido se conserva al cambiar de pestaña. */
    private val viewModel: GraficosViewModel by viewModels({ requireParentFragment().requireParentFragment() })

    override fun onViewCreated(view: View, savedInstanceState: Bundle?) {
        super.onViewCreated(view, savedInstanceState)
        val vista = FragmentGraficosBinding.bind(view)
        vista.grafico.alElegir = viewModel::elegirPeriodo
        vista.circulo.circuloDibujo.alElegir = { parte -> sinMoverElCirculo(vista) { elegir(vista, parte) } }
        vista.circulo.verUnidades.text = abierta.empresa.unidadMedida.replaceFirstChar { it.titlecase() }
        vista.circulo.verUnidades.setOnClickListener { viewModel.verEnDinero(false) }
        vista.circulo.verDinero.setOnClickListener { viewModel.verEnDinero(true) }

        // Se muestra otra vez cuando llegan los datos y cuando se elige algo.
        abierta.estado.observe(viewLifecycleOwner) {
            ubicarLista(vista)
            mostrar(vista)
        }
        viewModel.seleccion.observe(viewLifecycleOwner) { mostrar(vista) }
        viewModel.enDinero.observe(viewLifecycleOwner) { mostrar(vista) }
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

        // Sin reparto, la tendencia de "Todo" se ve igual: la API sí entrega el total de cada periodo.
        val motivo = motivoSinReparto(presupuesto, seleccion)
        vista.sinReparto.mostrar(motivo)
        vista.tendencia.isVisible = motivo == null || seleccion.categoriaId == null
        vista.circulo.root.isVisible = motivo == null
        mostrarTendencia(vista, datos, presupuesto, seleccion)
        if (motivo == null) mostrarCirculo(vista, datos, presupuesto, seleccion)

        // Sin con qué escribir la cuenta no hay nada que abrir.
        val cuenta = cuenta(abierta.empresa, datos, presupuesto, estado.proyeccion, seleccion)
        vista.plegableCuenta.isVisible = cuenta != null
        mostrarCuenta(vista.cuenta, cuenta)
    }

    private fun mostrarBotones(vista: FragmentGraficosBinding, datos: DatosEmpresa, seleccion: Seleccion) {
        val categorias = datos.categorias.map { Opcion(it.id, it.nombre) }
        llenar(vista.categorias, R.string.graficos_todo, categorias, seleccion.categoriaId) { elegirCategoria(vista, it) }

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

    private fun elegirCategoria(vista: FragmentGraficosBinding, id: Long?) {
        viewModel.elegirCategoria(id)
        vista.filaProductos.scrollTo(0, 0)
    }

    /** Una categoría o un producto. Sin [id], todos. */
    private class Opcion(val id: Long?, val nombre: String)

    /** Pone un botón por opción, con el de todos primero. */
    private fun llenar(
        fila: ViewGroup,
        @StringRes todos: Int,
        opciones: List<Opcion>,
        elegida: Long?,
        alTocar: (Long?) -> Unit,
    ) {
        val botones = listOf(Opcion(null, getString(todos))) + opciones
        fila.completar(botones.size) { BotonGraficoBinding.inflate(layoutInflater, fila, true) }

        for ((boton, opcion) in fila.children.zip(botones.asSequence())) {
            (boton as TextView).text = opcion.nombre
            // Lo que se elige en el círculo puede tener su botón fuera de la pantalla.
            val elegido = opcion.id == elegida
            if (elegido && !boton.isSelected) fila.post { deslizarHasta(boton) }
            boton.isSelected = elegido
            boton.setOnClickListener { alTocar(opcion.id) }
        }
    }

    /** Deja [cantidad] vistas. Las que ya están se usan otra vez, para que no parpadeen. */
    private fun ViewGroup.completar(cantidad: Int, agregar: () -> Unit) {
        while (childCount < cantidad) agregar()
        if (childCount > cantidad) removeViews(cantidad, childCount - cantidad)
    }

    /** Mueve la fila de botones hasta que [boton] se vea completo, con el margen de la pantalla a cada lado. */
    private fun deslizarHasta(boton: View) {
        val margen = (MARGEN * boton.resources.displayMetrics.density).toInt()
        boton.requestRectangleOnScreen(Rect(-margen, 0, boton.width + margen, boton.height))
    }

    private fun mostrarTendencia(
        vista: FragmentGraficosBinding,
        datos: DatosEmpresa,
        presupuesto: Presupuesto,
        seleccion: Seleccion,
    ) {
        vista.pregunta.mostrar(pregunta(datos, seleccion))
        val tendencia = tendencia(datos, presupuesto, seleccion)
        vista.unidades.text = conUnidad(tendencia.elegido.unidades)
        vista.frase.mostrar(tendencia.frase)
        vista.diferencia.mostrar(tendencia.diferencia)
        // Conserva su lugar aunque no haya, para que el gráfico no se mueva al pasar de un periodo a otro.
        if (tendencia.diferencia == null) vista.diferencia.isInvisible = true
        vista.grafico.mostrar(tendencia)
    }

    private fun mostrarCirculo(
        vista: FragmentGraficosBinding,
        datos: DatosEmpresa,
        presupuesto: Presupuesto,
        seleccion: Seleccion,
    ) {
        val enDinero = checkNotNull(viewModel.enDinero.value)
        val circulo = circulo(abierta.empresa, datos, presupuesto, seleccion, enDinero)
        with(vista.circulo) {
            verUnidades.isSelected = !enDinero
            verDinero.isSelected = enDinero
            ventasBrutas.isVisible = enDinero && circulo.aviso == null
            // Al pasar de un periodo a otro en la tendencia, el círculo es el mismo: no se llena otra vez.
            if (root.tag == circulo) return
            root.tag = circulo

            circuloPregunta.mostrar(circulo.titulo)
            circuloFrase.mostrar(circulo.frase)
            circuloAviso.mostrar(circulo.aviso)
            circuloConLista.isVisible = circulo.aviso == null
            circuloDibujo.mostrar(circulo.partes)
            circuloNumero.text = circulo.centro?.numero
            circuloDebajo.text = circulo.centro?.debajo
        }
        llenarLista(vista, circulo.filas)
    }

    private fun llenarLista(vista: FragmentGraficosBinding, partes: List<Parte>) {
        val lista = vista.circulo.circuloLista
        lista.completar(partes.size) { FilaCirculoBinding.inflate(layoutInflater, lista, true) }
        for ((fila, parte) in lista.children.zip(partes.asSequence())) {
            llenarFila(FilaCirculoBinding.bind(fila), parte)
            val elegida = parte.estado == Parte.Estado.ELEGIDA
            fila.isSelected = elegida
            fila.setOnClickListener {
                sinMoverElCirculo(vista) { if (elegida) elegirCategoria(vista, null) else elegir(vista, parte) }
            }
            // "Otras" son varias categorías: no se puede elegir.
            fila.isClickable = parte.categoriaId != null
        }
    }

    /** Un producto va sin color y con la letra un poco más chica, debajo de su categoría. */
    private fun llenarFila(fila: FilaCirculoBinding, parte: Parte) {
        fila.color.isInvisible = parte.productoId != null
        (fila.color.background.mutate() as GradientDrawable).setColor(requireContext().colorDe(parte))
        fila.nombre.text = parte.nombre ?: getString(R.string.graficos_otras)
        fila.porcentaje.text = parte.porcentaje
        fila.cantidad.text = parte.cantidad

        val letra = if (parte.productoId != null) LETRA_PRODUCTO else LETRA_CATEGORIA
        fila.nombre.textSize = letra
        fila.porcentaje.textSize = letra
    }

    /** Lo que se tocó en el círculo o en su lista. Tiene el mismo efecto que los botones de arriba. */
    private fun elegir(vista: FragmentGraficosBinding, parte: Parte) {
        when {
            parte.productoId != null -> viewModel.elegirProducto(parte.productoId)
            parte.categoriaId != null -> elegirCategoria(vista, parte.categoriaId)
        }
    }

    /** Hace el [cambio] y deja el círculo donde estaba, aunque arriba aparezca o se vaya la fila de productos. */
    private fun sinMoverElCirculo(vista: FragmentGraficosBinding, cambio: () -> Unit) {
        val antes = altura(vista.circulo.circuloConLista)
        cambio()
        // Se corrige justo antes de dibujar, para que el salto no se vea.
        vista.contenido.doOnPreDraw { it.scrollBy(0, altura(vista.circulo.circuloConLista) - antes) }
        vista.contenido.invalidate()
    }

    /** A qué altura de la pantalla está ahora. */
    private fun altura(vista: View): Int = IntArray(2).also(vista::getLocationInWindow)[1]

    /**
     * La lista va al lado del círculo si ahí entra la fila más ancha de la empresa, aunque ahora no se vea. Así el
     * círculo no cambia de lugar al elegir algo.
     */
    private fun ubicarLista(vista: FragmentGraficosBinding) {
        val datos = abierta.estado.value?.datos ?: return
        val presupuesto = abierta.estado.value?.presupuesto ?: return
        val fila = FilaCirculoBinding.inflate(layoutInflater, vista.circulo.circuloLista, false)
        val anchos = todasLasFilas(abierta.empresa, datos, presupuesto).map { parte ->
            llenarFila(fila, parte)
            fila.root.measure(View.MeasureSpec.UNSPECIFIED, View.MeasureSpec.UNSPECIFIED)
            fila.root.measuredWidth
        }
        vista.circulo.circuloConLista.anchoFila = anchos.maxOrNull() ?: 0
    }

    /** Llena "Ver cómo se calculó". El plegable queda como estaba, abierto o cerrado. */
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

        /** El de la pantalla, en dp. */
        const val MARGEN = 20

        const val LETRA_CATEGORIA = 16f
        const val LETRA_PRODUCTO = 15f
    }
}
