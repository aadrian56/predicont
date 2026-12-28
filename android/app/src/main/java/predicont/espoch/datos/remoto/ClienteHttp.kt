package predicont.espoch.datos.remoto

import kotlinx.serialization.json.Json
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import retrofit2.Retrofit
import retrofit2.converter.kotlinx.serialization.asConverterFactory
import retrofit2.create

/** Si la API agrega un campo, se ignora: así no deja de funcionar una app ya instalada. */
val formatoJson = Json { ignoreUnknownKeys = true }

/** El cliente que usan todas las consultas. */
fun crearClienteHttp(): OkHttpClient = OkHttpClient()

fun crearApi(direccion: String, cliente: OkHttpClient): ApiPredicont =
    Retrofit.Builder()
        .baseUrl(direccion)
        .client(cliente)
        .addConverterFactory(formatoJson.asConverterFactory("application/json".toMediaType()))
        .build()
        .create()
