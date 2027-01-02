package predicont.espoch.datos.remoto

import kotlinx.serialization.SerializationException
import okhttp3.Interceptor
import okhttp3.Request
import okhttp3.Response
import okhttp3.ResponseBody.Companion.toResponseBody
import predicont.espoch.datos.SesionRepositorio

/** Pone el token en cada consulta. Si la API lo rechaza, lo renueva y repite la consulta una vez. */
class InterceptorSesion(
    private val sesion: SesionRepositorio,
    private val api: ApiPredicont,
) : Interceptor {

    private val turno = Any()

    override fun intercept(chain: Interceptor.Chain): Response {
        val tokens = sesion.tokens ?: return chain.proceed(chain.request())
        val respuesta = chain.proceed(conToken(chain.request(), tokens))
        if (respuesta.code != 401) return respuesta
        respuesta.close()

        val codigo = renovar(tokens)
        if (codigo != 200) return sinDatos(respuesta, codigo)
        // No hay tokens si la persona salió mientras se renovaban.
        val nuevos = sesion.tokens ?: return sinDatos(respuesta, 401)

        val repetida = chain.proceed(conToken(chain.request(), nuevos))
        if (repetida.code == 401) sesion.cerrarPorLaApi(nuevos)
        return repetida
    }

    /**
     * Devuelve el código con que terminó: con 200 ya hay un token nuevo. Las consultas rechazadas a
     * la vez pasan de una en una, y desde la segunda encuentran el token ya renovado.
     */
    private fun renovar(vencidos: Tokens): Int = synchronized(turno) {
        if (sesion.tokens != vencidos) return 200

        val respuesta = try {
            api.renovar(Renovacion(vencidos.renovacion)).execute()
        } catch (error: SerializationException) {
            // Contestó algo que no se entiende. Se trata como una falla del servidor, porque aquí
            // solo puede salir una IOException: con cualquier otra, la app se cerraría.
            return 500
        }
        val nuevos = respuesta.body()
        if (nuevos == null) {
            if (respuesta.code() == 401) sesion.cerrarPorLaApi(vencidos)
            return respuesta.code()
        }
        sesion.reemplazar(vencidos, nuevos)
        return 200
    }

    private fun conToken(consulta: Request, tokens: Tokens): Request =
        consulta.newBuilder().header("Authorization", "Bearer ${tokens.acceso}").build()

    /** La consulta termina con el código que dio la renovación. */
    private fun sinDatos(respuesta: Response, codigo: Int): Response =
        respuesta.newBuilder().code(codigo).body("".toResponseBody()).build()
}
