package predicont.espoch.datos.remoto

import java.util.concurrent.TimeUnit
import kotlinx.serialization.json.Json
import okhttp3.Interceptor
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import retrofit2.Retrofit
import retrofit2.converter.kotlinx.serialization.asConverterFactory
import retrofit2.create

/** Si la API agrega un campo, se ignora: así no deja de funcionar una app ya instalada. */
val formatoJson = Json { ignoreUnknownKeys = true }

/** Espera hasta 90 segundos por cada respuesta, porque el servidor gratis tarda en volver. */
fun crearClienteHttp(vararg interceptores: Interceptor): OkHttpClient {
    val cliente = OkHttpClient.Builder().readTimeout(90, TimeUnit.SECONDS)
    interceptores.forEach { cliente.addInterceptor(it) }
    return cliente.build()
}

fun crearApi(direccion: String, cliente: OkHttpClient): ApiPredicont =
    Retrofit.Builder()
        .baseUrl(direccion)
        .client(cliente)
        .addConverterFactory(formatoJson.asConverterFactory("application/json".toMediaType()))
        .build()
        .create()
