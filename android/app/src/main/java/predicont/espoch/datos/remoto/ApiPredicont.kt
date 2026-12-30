package predicont.espoch.datos.remoto

import retrofit2.Call
import retrofit2.http.Body
import retrofit2.http.GET
import retrofit2.http.POST
import retrofit2.http.Path

/** Las direcciones de la API. Cada historia agrega aquí las que usa. */
interface ApiPredicont {

    @POST("api/sesion/")
    suspend fun iniciarSesion(@Body credenciales: Credenciales): Tokens

    /** Cambia la contraseña temporal y, de una vez, abre la sesión. */
    @POST("api/sesion/clave/")
    suspend fun crearClave(@Body clave: ClaveNueva): Tokens

    /** Sin `suspend`, porque la usa [InterceptorSesion], que ya trabaja fuera de la pantalla. */
    @POST("api/sesion/renovar/")
    fun renovar(@Body renovacion: Renovacion): Call<Tokens>

    @GET("api/empresas/")
    suspend fun empresas(): List<Empresa>

    @GET("api/empresas/{id}/resumen/")
    suspend fun resumen(@Path("id") id: Long): Resumen

    @GET("api/empresas/{id}/presupuesto/")
    suspend fun presupuesto(@Path("id") id: Long): Presupuesto

    @GET("api/empresas/{id}/datos/")
    suspend fun datos(@Path("id") id: Long): DatosEmpresa

    @GET("api/empresas/{id}/proyeccion/")
    suspend fun proyeccion(@Path("id") id: Long): Proyeccion
}
