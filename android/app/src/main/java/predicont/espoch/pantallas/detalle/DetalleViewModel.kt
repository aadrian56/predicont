package predicont.espoch.pantallas.detalle

import androidx.lifecycle.LiveData
import androidx.lifecycle.MutableLiveData
import androidx.lifecycle.ViewModel

/** El periodo elegido en la pestaña del detalle. No cambia el de "Gráficos". */
class DetalleViewModel : ViewModel() {

    private val _elegido = MutableLiveData<Int?>(null)

    /** Su número. Sin él, el primero por vender. */
    val elegido: LiveData<Int?> = _elegido

    fun elegir(numero: Int) {
        _elegido.value = numero
    }
}
