package predicont.espoch.datos

import java.math.BigDecimal
import kotlinx.coroutines.test.runTest
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import predicont.espoch.Casos
import predicont.espoch.datos.local.AlmacenDatosEnMemoria
import predicont.espoch.datos.remoto.Consultas
import predicont.espoch.datos.remoto.Indicadores
import predicont.espoch.datos.remoto.LineaPresupuesto
import predicont.espoch.datos.remoto.LineaVendida
import predicont.espoch.datos.remoto.Montos
import predicont.espoch.datos.remoto.PeriodoResumen
import predicont.espoch.datos.remoto.PeriodoTendencia
import predicont.espoch.datos.remoto.crearApi
import predicont.espoch.datos.remoto.crearClienteHttp

/** Las cuatro consultas de una empresa, con las respuestas reales de los casos del PLAN. */
class ConsultasDeEmpresaTest {

    private val servidor = MockWebServer()
    private lateinit var repositorio: EmpresaRepositorio

    @Before
    fun preparar() {
        servidor.start()
        val api = crearApi(servidor.url("/").toString(), crearClienteHttp())
        repositorio = EmpresaRepositorio(api, Consultas { true }, UltimosDatos(AlmacenDatosEnMemoria()))
    }

    @After
    fun apagar() = servidor.shutdown()

    private fun contesta(cuerpo: String, codigo: Int = 200) {
        servidor.enqueue(MockResponse().setResponseCode(codigo).setBody(cuerpo))
    }

    private fun decimal(texto: String) = BigDecimal(texto)

    @Test
    fun `cada consulta pide su direccion y entrega sus datos`() = runTest {
        for (consulta in listOf("resumen", "presupuesto", "datos", "proyeccion")) {
            contesta(Casos.texto("caso1/$consulta"))
        }

        assertEquals(Respuesta.Exito(Casos.caso1.resumen), repositorio.resumen(7))
        assertEquals(Respuesta.Exito(Casos.caso1.presupuesto), repositorio.presupuesto(7))
        assertEquals(Respuesta.Exito(Casos.caso1.datos), repositorio.datos(7))
        assertEquals(Respuesta.Exito(Casos.caso1.proyeccion), repositorio.proyeccion(7))

        for (consulta in listOf("resumen", "presupuesto", "datos", "proyeccion")) {
            assertEquals("GET /api/empresas/7/$consulta/ HTTP/1.1", servidor.takeRequest().requestLine)
        }
    }

    @Test
    fun `el resumen del Caso 1 trae los montos del CP-11 y del CP-12`() {
        val resumen = Casos.caso1.resumen

        assertEquals(
            Montos(
                unidades = 3960,
                ventasBrutas = decimal("152262.00"),
                descuento = decimal("2245.80"),
                ventasNetas = decimal("150016.20"),
                contado = decimal("90009.72"),
                credito = decimal("60006.48"),
            ),
            resumen.totales,
        )
        assertEquals(
            listOf(
                PeriodoResumen("Junio", 1240, decimal("47678.00")),
                PeriodoResumen("Julio", 1320, decimal("49625.40")),
                PeriodoResumen("Agosto", 1400, decimal("52712.80")),
            ),
            resumen.periodos,
        )
        assertEquals(
            Indicadores(decimal("38.45"), decimal("10.56"), decimal("1.47"), "Damas"),
            resumen.indicadores,
        )
        assertNull(resumen.mensaje)
        assertFalse(resumen.pendienteRecalculo)
    }

    @Test
    fun `el resumen del Caso 2 trae los montos del CP-11 y del CP-12`() {
        val resumen = Casos.caso2.resumen

        assertEquals(
            Montos(
                unidades = 1270,
                ventasBrutas = decimal("1903.70"),
                descuento = decimal("26.04"),
                ventasNetas = decimal("1877.66"),
                contado = decimal("1314.36"),
                credito = decimal("563.30"),
            ),
            resumen.totales,
        )
        assertEquals(listOf("T7", "T8", "T9", "T10"), resumen.periodos.map { it.etiqueta })
        assertEquals(
            Indicadores(decimal("1.50"), decimal("14.57"), decimal("1.37"), "Snacks"),
            resumen.indicadores,
        )
    }

    @Test
    fun `sin un precio llegan las unidades y los montos vacios, CP-20`() {
        val resumen = Casos.caso1SinPrecio.resumen
        val presupuesto = Casos.caso1SinPrecio.presupuesto

        assertEquals(Montos(3960, null, null, null, null, null), resumen.totales)
        assertEquals(PeriodoResumen("Junio", 1240, null), resumen.periodos.first())
        assertEquals(Indicadores(null, null, null, null), resumen.indicadores)
        assertEquals("Falta el precio de Niños.", resumen.mensaje)

        assertNull(presupuesto.porcentajeContado)
        assertEquals(listOf(558L, 434L, 248L), presupuesto.periodos.first().lineas.map { it.unidades })
        assertTrue(presupuesto.periodos.first().lineas.all { it.ventasBrutas == null && it.descuento == null })
        assertEquals("Falta el precio de Niños.", presupuesto.mensaje)
    }

    @Test
    fun `el presupuesto trae cada linea, con su categoria y su producto`() {
        val presupuesto = Casos.caso2.presupuesto
        val periodo = presupuesto.periodos[1]

        assertEquals(decimal("70.00"), presupuesto.porcentajeContado)
        assertEquals(8 to "T8", periodo.numero to periodo.etiqueta)
        assertEquals(decimal("438.96"), periodo.total.ventasNetas)
        val bebidas = periodo.lineas.first().categoriaId
        val snacks = periodo.lineas.last().categoriaId
        assertEquals(
            listOf(
                LineaPresupuesto(bebidas, "Bebidas", 1, "Jugo", decimal("0.6655"), 124, decimal("155.00"), decimal("0.00")),
                LineaPresupuesto(bebidas, "Bebidas", 2, "Agua", decimal("0.3345"), 62, decimal("49.60"), decimal("0.00")),
                LineaPresupuesto(snacks, "Snacks", null, null, decimal("0.3996"), 124, decimal("260.40"), decimal("26.04")),
            ),
            periodo.lineas,
        )
    }

    @Test
    fun `los datos traen las categorias en su orden y lo que ya se vendio`() {
        val datos = Casos.caso2.datos
        val (bebidas, snacks) = datos.categorias

        assertEquals("Bebidas" to listOf("Jugo", "Agua"), bebidas.nombre to bebidas.productos.map { it.nombre })
        assertEquals("Snacks" to emptyList<String>(), snacks.nombre to snacks.productos.map { it.nombre })
        assertEquals(listOf("T1", "T2", "T3", "T4", "T5", "T6"), datos.historial.map { it.etiqueta })
        assertEquals(210L, datos.historial.first().totalUnidades)
        assertEquals(
            listOf(
                LineaVendida(bebidas.id, bebidas.productos[0].id, 84),
                LineaVendida(bebidas.id, bebidas.productos[1].id, 42),
                LineaVendida(snacks.id, null, 84),
            ),
            datos.historial.first().lineas,
        )
    }

    @Test
    fun `la proyeccion trae la recta y la tendencia sin perder decimales`() {
        val proyeccion = Casos.caso1.proyeccion

        assertEquals(5, proyeccion.n)
        assertEquals(
            listOf("15.000000", "5000.000000", "55.000000", "15800.000000").map(::decimal),
            listOf(proyeccion.sumaX, proyeccion.sumaY, proyeccion.sumaX2, proyeccion.sumaXY),
        )
        assertEquals(decimal("760.00000000") to decimal("80.00000000"), proyeccion.a to proyeccion.b)
        assertEquals("Y = 760,0000 + 80,0000X", proyeccion.ecuacion)
        assertEquals(decimal("0.990712") to "ALTA", proyeccion.r2 to proyeccion.confiabilidad)
        assertEquals(listOf(1240L, 1320L, 1400L), proyeccion.periodos.map { it.unidades })
        assertEquals(PeriodoTendencia(1, "Enero", 850, 840), proyeccion.tendencia.first())
    }

    @Test
    fun `un monto que no es un numero se rechaza y la app sigue`() = runTest {
        contesta(Casos.texto("caso1/resumen").replace("150016.20", "ciento cincuenta mil"))

        assertEquals(Respuesta.Rechazada(200), repositorio.resumen(7))
    }

    @Test
    fun `un 403 y un 404 llegan con el motivo de la API`() = runTest {
        contesta("""{"detail": "No tienes acceso a esta empresa."}""", codigo = 403)
        contesta("""{"detail": "Esta empresa todavía no tiene una proyección."}""", codigo = 404)

        assertEquals(Respuesta.Rechazada(403, "No tienes acceso a esta empresa."), repositorio.resumen(7))
        assertEquals(
            Respuesta.Rechazada(404, "Esta empresa todavía no tiene una proyección."),
            repositorio.proyeccion(7),
        )
    }
}
