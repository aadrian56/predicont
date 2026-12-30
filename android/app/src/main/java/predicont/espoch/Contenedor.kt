package predicont.espoch

import android.content.Context
import android.net.ConnectivityManager
import android.net.NetworkCapabilities
import androidx.lifecycle.ViewModelProvider.AndroidViewModelFactory.Companion.APPLICATION_KEY
import androidx.lifecycle.viewmodel.CreationExtras
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import predicont.espoch.datos.EmpresaRepositorio
import predicont.espoch.datos.SesionRepositorio
import predicont.espoch.datos.UltimosDatos
import predicont.espoch.datos.local.DatosCifrados
import predicont.espoch.datos.local.SesionCifrada
import predicont.espoch.datos.remoto.AvisoServidor
import predicont.espoch.datos.remoto.Consultas
import predicont.espoch.datos.remoto.InterceptorSesion
import predicont.espoch.datos.remoto.crearApi
import predicont.espoch.datos.remoto.crearClienteHttp

/** Crea una sola vez los clientes de la API y los repositorios. */
class Contenedor(contexto: Context) {

    private val redes = contexto.getSystemService(ConnectivityManager::class.java)
    private val consultas = Consultas(::hayInternet)

    /** Su reloj dura lo mismo que la app. */
    val avisoServidor = AvisoServidor(CoroutineScope(SupervisorJob() + Dispatchers.Default))

    /** Para iniciar sesión y renovar. No lleva token: así la renovación nunca se llama a sí misma. */
    private val clienteSinToken = crearClienteHttp(avisoServidor)
    private val apiSinToken = crearApi(BuildConfig.URL_API, clienteSinToken)

    private val ultimosDatos = UltimosDatos(DatosCifrados(contexto))

    val sesionRepositorio =
        SesionRepositorio(apiSinToken, consultas, SesionCifrada(contexto), alCerrar = ultimosDatos::borrarTodo)

    /** Para todas las demás consultas: el mismo cliente, con el token de la sesión. */
    private val api = crearApi(
        BuildConfig.URL_API,
        clienteSinToken.newBuilder()
            .addInterceptor(InterceptorSesion(sesionRepositorio, apiSinToken))
            .build(),
    )

    val empresaRepositorio = EmpresaRepositorio(api, consultas, ultimosDatos)

    /** VALIDATED: Android ya comprobó que esa red sale a internet, no solo que está conectada. */
    private fun hayInternet(): Boolean {
        val red = redes.getNetworkCapabilities(redes.activeNetwork)
        return red != null && red.hasCapability(NetworkCapabilities.NET_CAPABILITY_VALIDATED)
    }
}

/** Para que la fábrica de cada ViewModel tome de aquí los repositorios que usa. */
val CreationExtras.contenedor: Contenedor
    get() = (checkNotNull(this[APPLICATION_KEY]) as PredicontApp).contenedor
