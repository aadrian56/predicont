package predicont.espoch.datos.remoto

import retrofit2.http.GET

/** Las direcciones de la API. Cada historia agrega aquí las que usa. */
interface ApiPredicont {

    @GET("api/empresas/")
    suspend fun empresas(): List<Empresa>
}
