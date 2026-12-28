package predicont.espoch

import android.content.Context
import android.net.ConnectivityManager
import android.net.NetworkCapabilities
import predicont.espoch.datos.EmpresaRepositorio
import predicont.espoch.datos.remoto.Consultas
import predicont.espoch.datos.remoto.crearApi
import predicont.espoch.datos.remoto.crearClienteHttp

/** Crea una sola vez el cliente de la API y los repositorios. */
class Contenedor(contexto: Context) {

    private val redes = contexto.getSystemService(ConnectivityManager::class.java)
    private val consultas = Consultas(::hayInternet)
    private val api = crearApi(BuildConfig.URL_API, crearClienteHttp())

    val empresaRepositorio = EmpresaRepositorio(api, consultas)

    /** VALIDATED: Android ya comprobó que esa red sale a internet, no solo que está conectada. */
    private fun hayInternet(): Boolean {
        val red = redes.getNetworkCapabilities(redes.activeNetwork)
        return red != null && red.hasCapability(NetworkCapabilities.NET_CAPABILITY_VALIDATED)
    }
}
