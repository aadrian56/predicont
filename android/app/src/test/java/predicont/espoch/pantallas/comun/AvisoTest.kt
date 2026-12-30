package predicont.espoch.pantallas.comun

import java.time.LocalDateTime
import java.time.ZoneId
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test
import predicont.espoch.Textos
import predicont.espoch.datos.Respuesta

class AvisoTest {

    private fun hora(anio: Int, mes: Int, dia: Int, hora: Int, minuto: Int) =
        LocalDateTime.of(anio, mes, dia, hora, minuto).atZone(ZoneId.systemDefault()).toInstant().toEpochMilli()

    private val fallas = mapOf(
        Respuesta.SinInternet to "No hay conexión a internet",
        Respuesta.SinRespuesta to "El servidor no responde",
        Respuesta.Rechazada(500) to "El servidor tuvo un problema",
        Respuesta.Rechazada(503) to "El servidor tuvo un problema",
        // Contestó algo que no se entiende, como una página web.
        Respuesta.Rechazada(200) to "El servidor tuvo un problema",
    )

    @Test
    fun `cada falla dice que paso y de cuando son los datos`() {
        for ((respuesta, titulo) in fallas) {
            val aviso = checkNotNull(avisoDe(respuesta, hora(2026, 12, 29, 15, 20)))

            assertEquals(titulo, aviso.titulo?.let(Textos::leer))
            assertEquals(
                "Estos son los últimos datos consultados, del 29/12/2026 a las 15:20.",
                Textos.leer(aviso.detalle),
            )
            assertEquals(Reintento.LISTO, aviso.reintento)
        }
    }

    @Test
    fun `sin nada guardado tambien se puede reintentar`() {
        for ((respuesta, titulo) in fallas) {
            val aviso = checkNotNull(avisoDe(respuesta, fecha = null))

            assertEquals(titulo, aviso.titulo?.let(Textos::leer))
            assertEquals("Todavía no hay datos guardados en este teléfono.", Textos.leer(aviso.detalle))
            assertEquals(Reintento.LISTO, aviso.reintento)
        }
    }

    @Test
    fun `si llego solo una parte lo dice`() {
        val aviso = checkNotNull(avisoDe(Respuesta.SinRespuesta, fecha = null, llegoUnaParte = true))

        assertEquals("Falta una parte de los datos.", Textos.leer(aviso.detalle))
    }

    @Test
    fun `solo el telefono sin internet lleva el icono`() {
        for (respuesta in fallas.keys) {
            assertEquals(respuesta == Respuesta.SinInternet, avisoDe(respuesta, null)?.sinInternet)
        }
    }

    @Test
    fun `no hay aviso si no falla o si reintentar no lo arregla`() {
        val respuestas = listOf(401, 403, 404, 429).map { Respuesta.Rechazada(it, "Motivo") } + Respuesta.Exito(1)
        for (respuesta in respuestas) assertNull(avisoDe(respuesta, 1_000))
    }

    @Test
    fun `mientras se espera dice solo de cuando son los datos`() {
        val aviso = avisoDeEspera(hora(2027, 1, 3, 9, 5))

        assertNull(aviso.titulo)
        assertEquals(
            "Estos son los últimos datos consultados, del 03/01/2027 a las 09:05.",
            Textos.leer(aviso.detalle),
        )
        assertEquals(Reintento.NO, aviso.reintento)
    }

    @Test
    fun `al reintentar el aviso sigue con el boton desactivado`() {
        val aviso = checkNotNull(avisoDe(Respuesta.SinInternet, 1_000))

        assertEquals(aviso.copy(reintento = Reintento.ESPERANDO), aviso.mientrasConsulta())
        assertEquals(avisoDeEspera(1_000), avisoDeEspera(1_000).mientrasConsulta())
    }
}
