package predicont.espoch.datos.remoto

import okhttp3.ResponseBody.Companion.toResponseBody
import retrofit2.Call
import retrofit2.HttpException
import retrofit2.Response

/** Una API sin red para probar los ViewModel: contesta lo que diga cada prueba. */
class ApiDePrueba : ApiPredicont {

    var alIniciar: suspend (Credenciales) -> Tokens = { throw rechazo(401) }
    var alCrearClave: suspend (ClaveNueva) -> Tokens = { throw rechazo(401) }
    var alPedirEmpresas: suspend () -> List<Empresa> = { emptyList() }
    var alPedirResumen: suspend (Long) -> Resumen = { throw rechazo(404) }
    var alPedirPresupuesto: suspend (Long) -> Presupuesto = { throw rechazo(404) }
    var alPedirDatos: suspend (Long) -> DatosEmpresa = { throw rechazo(404) }
    var alPedirProyeccion: suspend (Long) -> Proyeccion = { throw rechazo(404) }

    override suspend fun iniciarSesion(credenciales: Credenciales) = alIniciar(credenciales)

    override suspend fun crearClave(clave: ClaveNueva) = alCrearClave(clave)

    override fun renovar(renovacion: Renovacion): Call<Tokens> = throw UnsupportedOperationException()

    override suspend fun empresas() = alPedirEmpresas()

    override suspend fun resumen(id: Long) = alPedirResumen(id)

    override suspend fun presupuesto(id: Long) = alPedirPresupuesto(id)

    override suspend fun datos(id: Long) = alPedirDatos(id)

    override suspend fun proyeccion(id: Long) = alPedirProyeccion(id)
}

/** Lo que recibe la app cuando la API contesta con un error. */
fun rechazo(codigo: Int, cuerpo: String = "{}") =
    HttpException(Response.error<Any>(codigo, cuerpo.toResponseBody()))
