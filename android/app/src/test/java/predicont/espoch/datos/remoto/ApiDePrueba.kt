package predicont.espoch.datos.remoto

import okhttp3.ResponseBody.Companion.toResponseBody
import retrofit2.Call
import retrofit2.HttpException
import retrofit2.Response

/** Una API sin red para probar los ViewModel: contesta lo que diga cada prueba. */
class ApiDePrueba : ApiPredicont {

    var alIniciar: suspend (Credenciales) -> Tokens = { throw rechazo(401) }
    var alPedirEmpresas: suspend () -> List<Empresa> = { emptyList() }

    override suspend fun iniciarSesion(credenciales: Credenciales) = alIniciar(credenciales)

    override fun renovar(renovacion: Renovacion): Call<Tokens> = throw UnsupportedOperationException()

    override suspend fun empresas() = alPedirEmpresas()
}

/** Lo que recibe la app cuando la API contesta con un error. */
fun rechazo(codigo: Int, cuerpo: String = "{}") =
    HttpException(Response.error<Any>(codigo, cuerpo.toResponseBody()))
