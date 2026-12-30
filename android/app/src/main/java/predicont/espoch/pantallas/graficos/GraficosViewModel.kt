package predicont.espoch.pantallas.graficos

import androidx.lifecycle.LiveData
import androidx.lifecycle.MutableLiveData
import androidx.lifecycle.ViewModel
import predicont.espoch.datos.remoto.DatosEmpresa
import predicont.espoch.datos.remoto.Presupuesto
import predicont.espoch.pantallas.comun.yaVendidos

/**
 * Lo elegido en "Gráficos". Sin categoría es "Todo"; sin producto, la categoría completa; y sin periodo,
 * el primero por vender.
 */
data class Seleccion(val categoriaId: Long? = null, val productoId: Long? = null, val periodo: Int? = null) {

    /** Lo elegido, sin lo que ya no existe: en la web se pudo eliminar. */
    fun vigente(datos: DatosEmpresa, presupuesto: Presupuesto): Seleccion {
        val categoria = datos.categorias.find { it.id == categoriaId }
        val producto = categoria?.productos?.find { it.id == productoId }
        val numeros = yaVendidos(datos, presupuesto).map { it.numero } + presupuesto.periodos.map { it.numero }
        return Seleccion(categoria?.id, producto?.id, periodo.takeIf { it in numeros })
    }

    /** Cómo se llama lo elegido: el producto o, si no hay, la categoría. Con "Todo", `null`. */
    fun nombre(datos: DatosEmpresa): String? {
        val categoria = datos.categorias.find { it.id == categoriaId }
        return categoria?.productos?.find { it.id == productoId }?.nombre ?: categoria?.nombre
    }
}

/**
 * Guarda lo elegido en un solo lugar. De aquí lo leen los botones, las gráficas y "Ver cómo se calculó", y
 * por eso cambian a la vez.
 */
class GraficosViewModel : ViewModel() {

    private val _seleccion = MutableLiveData(Seleccion())
    val seleccion: LiveData<Seleccion> = _seleccion

    private val _enDinero = MutableLiveData(false)

    /** Si el círculo va en dinero. Si no, en unidades. No cambia al elegir otra cosa. */
    val enDinero: LiveData<Boolean> = _enDinero

    /** Con `null` vuelve a "Todo". El periodo sigue elegido. */
    fun elegirCategoria(id: Long?) = cambiar { copy(categoriaId = id, productoId = null) }

    /** Un producto de la categoría elegida. Con `null` vuelve a la categoría completa. */
    fun elegirProducto(id: Long?) = cambiar { copy(productoId = id) }

    fun elegirPeriodo(numero: Int) = cambiar { copy(periodo = numero) }

    fun verEnDinero(si: Boolean) {
        _enDinero.value = si
    }

    private fun cambiar(cambio: Seleccion.() -> Seleccion) {
        _seleccion.value = checkNotNull(_seleccion.value).cambio()
    }
}
