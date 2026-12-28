package predicont.espoch.pantallas.empresas

import android.view.LayoutInflater
import android.view.ViewGroup
import androidx.recyclerview.widget.DiffUtil
import androidx.recyclerview.widget.ListAdapter
import androidx.recyclerview.widget.RecyclerView
import predicont.espoch.databinding.ItemEmpresaBinding
import predicont.espoch.datos.remoto.Empresa

/** La lista de empresas. Por ahora, solo los nombres: TI-21.1 los cambia por tarjetas. */
class EmpresasAdapter : ListAdapter<Empresa, EmpresasAdapter.Fila>(Diferencias) {

    class Fila(val vista: ItemEmpresaBinding) : RecyclerView.ViewHolder(vista.root)

    override fun onCreateViewHolder(parent: ViewGroup, viewType: Int) =
        Fila(ItemEmpresaBinding.inflate(LayoutInflater.from(parent.context), parent, false))

    override fun onBindViewHolder(holder: Fila, position: Int) {
        holder.vista.nombre.text = getItem(position).nombre
    }

    private object Diferencias : DiffUtil.ItemCallback<Empresa>() {
        override fun areItemsTheSame(oldItem: Empresa, newItem: Empresa) = oldItem.id == newItem.id
        override fun areContentsTheSame(oldItem: Empresa, newItem: Empresa) = oldItem == newItem
    }
}
