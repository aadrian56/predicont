package predicont.espoch.pantallas.graficos

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import predicont.espoch.Caso
import predicont.espoch.Casos
import predicont.espoch.R
import predicont.espoch.datos.remoto.Categoria
import predicont.espoch.datos.remoto.DatosEmpresa
import predicont.espoch.datos.remoto.LineaVendida
import predicont.espoch.datos.remoto.Montos
import predicont.espoch.datos.remoto.PeriodoPresupuesto
import predicont.espoch.datos.remoto.PeriodoVendido
import predicont.espoch.datos.remoto.Presupuesto
import predicont.espoch.datos.remoto.Producto
import predicont.espoch.pantallas.comun.Diferencia
import predicont.espoch.pantallas.comun.Texto

/** Qué se dibuja y qué se lee en la tendencia. Los valores son los de HU-23, sección 1. */
class TendenciaTest {

    private fun elegir(caso: Caso, nombre: String, periodo: Int? = null): Seleccion {
        val (categoria, producto) = caso.buscar(nombre)
        return Seleccion(categoria, producto, periodo)
    }

    private fun tendenciaDe(caso: Caso, nombre: String = "Todo", periodo: Int? = null) =
        tendencia(caso.datos, caso.presupuesto, elegir(caso, nombre, periodo))

    private fun unidades(puntos: List<Punto>) = puntos.map { it.unidades }

    private fun frase(id: Int, periodo: String) = Texto.Propio(id, listOf(periodo))

    /** Una empresa sin categorías elegidas, con un periodo por vender: para las ventas que bajan o no cambian. */
    private fun sencilla(vendidas: List<Long>, porVender: Long): Tendencia {
        val historial = vendidas.mapIndexed { i, unidades -> PeriodoVendido(i + 1, "M${i + 1}", unidades, emptyList()) }
        val siguiente = vendidas.size + 1
        val total = Montos(porVender, null, null, null, null, null)
        return tendencia(
            DatosEmpresa(emptyList(), historial),
            Presupuesto(null, null, listOf(PeriodoPresupuesto(siguiente, "M$siguiente", emptyList(), total))),
            Seleccion(),
        )
    }

    // Qué se lee

    @Test
    fun `al abrir se lee el primer periodo por vender`() {
        val caso1 = tendenciaDe(Casos.caso1)
        assertEquals(Punto(6, "Junio", 1240), caso1.elegido)
        assertEquals(Diferencia(70, "Mayo"), caso1.diferencia)
        assertEquals(frase(R.string.graficos_se_esperan, "junio"), caso1.frase)

        val caso2 = tendenciaDe(Casos.caso2)
        assertEquals(Punto(7, "T7", 296), caso2.elegido)
        assertEquals(Diferencia(15, "T6"), caso2.diferencia)
        assertEquals(frase(R.string.graficos_se_esperan, "T7"), caso2.frase)
    }

    @Test
    fun `cada periodo por vender se compara con el ultimo vendido`() {
        val esperadas = listOf(
            Triple(Casos.caso1, "Todo", listOf(70L, 150L, 230L)),
            Triple(Casos.caso1, "Damas", listOf(31L, 67L, 103L)),
            Triple(Casos.caso1, "Caballeros", listOf(24L, 52L, 80L)),
            Triple(Casos.caso1, "Niños", listOf(15L, 31L, 47L)),
            Triple(Casos.caso2, "Todo", listOf(15L, 29L, 44L, 58L)),
            Triple(Casos.caso2, "Bebidas", listOf(9L, 17L, 26L, 35L)),
            Triple(Casos.caso2, "Jugo", listOf(6L, 12L, 18L, 24L)),
            Triple(Casos.caso2, "Agua", listOf(3L, 5L, 8L, 11L)),
            Triple(Casos.caso2, "Snacks", listOf(6L, 12L, 18L, 23L)),
        )

        for ((caso, nombre, diferencias) in esperadas) {
            val leidas = caso.presupuesto.periodos.map { tendenciaDe(caso, nombre, it.numero).diferencia?.cantidad }
            assertEquals(nombre, diferencias, leidas)
        }
    }

    @Test
    fun `un periodo vendido se lee sin diferencia`() {
        val tendencia = tendenciaDe(Casos.caso1, "Damas", periodo = 5)

        assertEquals(Punto(5, "Mayo", 527), tendencia.elegido)
        assertNull(tendencia.diferencia)
        assertEquals(frase(R.string.graficos_se_vendieron, "mayo"), tendencia.frase)
    }

    /** CP-05, con un solo periodo por vender, y CP-14. */
    @Test
    fun `las ventas pueden bajar hasta 0 o no cambiar`() {
        val baja = sencilla(listOf(500, 400, 300, 200, 100), porVender = 0)
        assertEquals(Punto(6, "M6", 0), baja.elegido)
        assertEquals(Diferencia(-100, "M5"), baja.diferencia)
        assertEquals(frase(R.string.graficos_se_esperan, "M6"), baja.frase)

        assertEquals(Diferencia(0, "M5"), sencilla(List(5) { 100 }, porVender = 100).diferencia)
    }

    @Test
    fun `la pregunta nombra lo elegido`() {
        val caso = Casos.caso2
        fun pregunta(nombre: String) = pregunta(caso.datos, elegir(caso, nombre))

        assertEquals(Texto.Propio(R.string.graficos_cuanto_todo), pregunta("Todo"))
        assertEquals(frase(R.string.graficos_cuanto_de, "Bebidas"), pregunta("Bebidas"))
        assertEquals(frase(R.string.graficos_cuanto_de, "Jugo"), pregunta("Jugo"))
    }

    // Qué se dibuja

    @Test
    fun `lo que esta por vender sale del ultimo vendido`() {
        val tendencia = tendenciaDe(Casos.caso1)

        assertEquals(listOf(850L, 920L, 980L, 1080L, 1170L), unidades(tendencia.lineaVendida))
        assertEquals(listOf(1170L, 1240L, 1320L, 1400L), unidades(tendencia.lineaPorVender))
        assertEquals((1..8).toList(), tendencia.puntos.map { it.numero })
    }

    /** CP-34 */
    @Test
    fun `lo registrado despues de proyectar no sale dos veces`() {
        assertEquals(tendenciaDe(Casos.caso1), tendenciaDe(Casos.caso1ConJunio))
    }

    /** CP-34, con lo que entrega la API después de proyectar otra vez. */
    @Test
    fun `al proyectar otra vez lo registrado sale como vendido`() {
        val caso = Casos.caso1ConJunio
        val nuevos = listOf(Punto(7, "Julio", 1327), Punto(8, "Agosto", 1408), Punto(9, "Septiembre", 1490))
        val periodos = caso.presupuesto.periodos.zip(nuevos) { periodo, (numero, etiqueta, unidades) ->
            periodo.copy(numero, etiqueta, total = periodo.total.copy(unidades = checkNotNull(unidades)))
        }
        val tendencia = tendencia(caso.datos, caso.presupuesto.copy(periodos = periodos), Seleccion())

        assertEquals(Punto(6, "Junio", 1250), tendencia.vendidos.last())
        assertEquals("junio sale una sola vez", (1..9).toList(), tendencia.puntos.map { it.numero })
        assertEquals(nuevos, tendencia.porVender)
        assertEquals(Punto(7, "Julio", 1327), tendencia.elegido)
        assertEquals(Diferencia(77, "Junio"), tendencia.diferencia)
    }

    /** Un producto que empezó a venderse en T3 y del que no se registró T6. */
    @Test
    fun `un periodo sin dato se salta`() {
        val caso = Casos.caso2
        val (bebidas, jugo) = caso.buscar("Jugo")
        val sinDato = setOf(1, 2, 6)
        val datos = caso.datos.copy(
            historial = caso.datos.historial.map { periodo ->
                if (periodo.numero !in sinDato) return@map periodo
                periodo.copy(lineas = periodo.lineas.map { if (it.productoId == jugo) it.copy(unidades = null) else it })
            },
        )

        val enT7 = tendencia(datos, caso.presupuesto, Seleccion(bebidas, jugo, 7))
        assertEquals(listOf(null, null, 91L, 102L, 108L, null, 118L, 124L, 130L, 136L), unidades(enT7.puntos))
        assertEquals(listOf(3, 4, 5), enT7.lineaVendida.map { it.numero })
        assertEquals(listOf(5, 7, 8, 9, 10), enT7.lineaPorVender.map { it.numero })
        assertNull("no hay con qué comparar", enT7.diferencia)

        val enT6 = tendencia(datos, caso.presupuesto, Seleccion(bebidas, jugo, 6))
        assertEquals(frase(R.string.graficos_sin_ventas, "T6"), enT6.frase)
    }

    @Test
    fun `si se elimina el ultimo periodo se compara con el anterior`() {
        val caso = Casos.caso1
        val sinMayo = caso.datos.copy(historial = caso.datos.historial.dropLast(1))
        val tendencia = tendencia(sinMayo, caso.presupuesto, Seleccion())

        assertEquals(Diferencia(160, "Abril"), tendencia.diferencia)
        assertEquals(listOf(4, 6, 7, 8), tendencia.lineaPorVender.map { it.numero })
    }

    @Test
    fun `sin nada vendido se ve lo que esta por vender`() {
        val caso = Casos.caso1
        val tendencia = tendencia(caso.datos.copy(historial = emptyList()), caso.presupuesto, Seleccion())

        assertEquals(Punto(6, "Junio", 1240), tendencia.elegido)
        assertNull(tendencia.diferencia)
        assertEquals(emptyList<Punto>(), tendencia.lineaVendida)
        assertEquals(listOf(6, 7, 8), tendencia.lineaPorVender.map { it.numero })
    }

    // Por qué no hay reparto

    @Test
    fun `en los Casos 1 y 2 todo tiene reparto`() {
        for (nombre in listOf("Todo", "Damas", "Caballeros", "Niños")) {
            assertNull(nombre, motivoSinReparto(Casos.caso1.presupuesto, elegir(Casos.caso1, nombre)))
        }
        for (nombre in listOf("Todo", "Bebidas", "Jugo", "Agua", "Snacks")) {
            assertNull(nombre, motivoSinReparto(Casos.caso2.presupuesto, elegir(Casos.caso2, nombre)))
        }
    }

    /** CP-20: el mensaje de la API es por el precio, y las unidades sí están repartidas. */
    @Test
    fun `que falte un precio no quita el reparto`() {
        val caso = Casos.caso1SinPrecio

        assertEquals("Falta el precio de Niños.", caso.presupuesto.mensaje)
        assertNull(motivoSinReparto(caso.presupuesto, elegir(caso, "Todo")))
        assertNull(motivoSinReparto(caso.presupuesto, elegir(caso, "Niños")))
    }

    /** CP-17 */
    @Test
    fun `sin reparto se lee el motivo de la API`() {
        val caso = Casos.sinReparto
        val motivo = Texto.DeLaApi(
            "La empresa no tiene ventas en el historial, así que no se puede hacer la distribución calculada; " +
                "usa la participación manual.",
        )

        assertEquals(motivo, motivoSinReparto(caso.presupuesto, elegir(caso, "Todo")))
        assertEquals(motivo, motivoSinReparto(caso.presupuesto, elegir(caso, "A")))
    }

    @Test
    fun `lo que se agrego despues de proyectar todavia no tiene reparto`() {
        val caso = Casos.caso2
        val (bebidas, _) = caso.buscar("Bebidas")
        val motivo = Texto.Propio(R.string.graficos_sin_proyectar)

        assertEquals("una categoría", motivo, motivoSinReparto(caso.presupuesto, Seleccion(99)))
        assertEquals("un producto", motivo, motivoSinReparto(caso.presupuesto, Seleccion(bebidas, 99)))
    }

    @Test
    fun `una categoria nueva se puede elegir aunque no tenga datos`() {
        val caso = Casos.caso1
        val gorras = Categoria(99, "Gorras", listOf(Producto(98, "Lana")))
        val datos = caso.datos.copy(
            categorias = caso.datos.categorias + gorras,
            historial = caso.datos.historial.map { it.copy(lineas = it.lineas + LineaVendida(99, 98, null)) },
        )

        val tendencia = tendencia(datos, caso.presupuesto, Seleccion(99, 98))
        assertEquals(List(8) { null }, unidades(tendencia.puntos))
        assertEquals(frase(R.string.graficos_cuanto_de, "Lana"), pregunta(datos, Seleccion(99, 98)))
    }

    // Los ejes

    @Test
    fun `el eje de unidades empieza en 0 y lleva cuatro marcas redondas`() {
        val esperadas = mapOf(
            1400L to listOf(0L, 500L, 1000L, 1500L), // Caso 1
            339L to listOf(0L, 150L, 300L, 450L), // Caso 2
            630L to listOf(0L, 250L, 500L, 750L), // Damas
            500L to listOf(0L, 200L, 400L, 600L), // CP-05
            1500L to listOf(0L, 500L, 1000L, 1500L),
            1501L to listOf(0L, 750L, 1500L, 2250L),
            7L to listOf(0L, 3L, 6L, 9L), // Las unidades son enteras: no hay marcas como 2,5.
            20L to listOf(0L, 10L, 20L, 30L), // Tampoco de 7 en 7.
            0L to listOf(0L, 1L, 2L, 3L), // CP-17
            2_147_483_647L to listOf(0L, 750_000_000L, 1_500_000_000L, 2_250_000_000L),
        )

        assertEquals(esperadas, esperadas.mapValues { (mayor, _) -> marcas(mayor) })
    }

    @Test
    fun `un nombre se corre para no salirse del dibujo`() {
        val dentro = Lugar(4f, 104f)

        assertEquals(Lugar(40f, 60f), ubicar(centro = 50f, ancho = 20f, dentro))
        assertEquals("a la izquierda", Lugar(4f, 24f), ubicar(centro = 6f, ancho = 20f, dentro))
        assertEquals("a la derecha", Lugar(84f, 104f), ubicar(centro = 103f, ancho = 20f, dentro))
    }

    /**
     * Los nombres que se ven, sin contar el del elegido, en el gráfico de un celular de 360 dp ([total] 318) o de
     * 412 dp (370). Las medidas son las de la pantalla: a la izquierda van las marcas y a la derecha queda un margen.
     */
    private fun nombres(cuantos: Int, ancho: Float, elegido: Int, total: Float): List<Int> {
        val columna = (total - 51 - 12) / cuantos
        val dentro = Lugar(4f, total - 4)
        val lugares = List(cuantos) { ubicar(centro = 51 + columna * (it + 0.5f), ancho, dentro) }
        val recuadro = ubicar(centro = 51 + columna * (elegido - 0.5f), ancho + 12, dentro)
        val vistos = nombresQueSeVen(lugares, recuadro, entreNombres = 6f, alRecuadro = 4f)

        for ((derecha, izquierda) in vistos.zipWithNext()) {
            assertTrue("$izquierda y $derecha", lugares[izquierda].hasta + 6 <= lugares[derecha].desde)
        }
        for (i in vistos) {
            val libre = lugares[i].hasta + 4 <= recuadro.desde || recuadro.hasta + 4 <= lugares[i].desde
            assertTrue("$i y el elegido", libre)
        }
        return vistos.map { it + 1 }.sorted()
    }

    @Test
    fun `en un celular grande entran todos los nombres de los Casos 1 y 2`() {
        assertEquals(listOf(1, 2, 3, 4, 5, 7, 8), nombres(cuantos = 8, ancho = 26f, elegido = 6, total = 370f))
        assertEquals(listOf(1, 2, 3, 4, 5, 6, 8, 9, 10), nombres(cuantos = 10, ancho = 15f, elegido = 7, total = 370f))
    }

    @Test
    fun `en uno angosto salen de dos en dos, contando desde el ultimo`() {
        assertEquals(listOf(2, 4, 8), nombres(cuantos = 8, ancho = 26f, elegido = 6, total = 318f))
        // Los que se montarían con el recuadro del elegido no salen, aunque les toque.
        assertEquals(listOf(2, 4), nombres(cuantos = 8, ancho = 26f, elegido = 7, total = 318f))
    }

    @Test
    fun `con muchos periodos o nombres largos ninguno se monta sobre otro`() {
        for (total in listOf(318f, 370f)) {
            for ((cuantos, ancho) in listOf(1 to 26f, 8 to 120f, 27 to 15f, 27 to 120f, 107 to 21f, 107 to 120f)) {
                for (elegido in 1..cuantos) nombres(cuantos, ancho, elegido, total)
            }
        }
        assertEquals(listOf(3, 6, 9, 12, 15, 18, 21, 27), nombres(cuantos = 27, ancho = 15f, elegido = 24, total = 318f))
    }

    @Test
    fun `los nombres largos se cortan, como en la web`() {
        val cortos = mapOf(
            "Septiembre 2026" to "Sep",
            "Semana 09" to "09",
            "T10" to "T10",
            "Feria del verano" to "Feria del verano", // 16 letras
            "Feria del verano 2" to "2",
            "Temporada de fiestas" to "Temporada de fi…",
            "Feria de otoño larga" to "Feria de otoño…", // Sin un espacio antes de los puntos.
        )

        assertEquals(cortos, cortos.mapValues { (etiqueta, _) -> nombreEnEje(etiqueta) })
    }

    @Test
    fun `el dedo elige el periodo mas cercano hacia los lados`() {
        val seguidos = (1..8).toList()
        assertEquals(listOf(1, 1, 5, 6, 8, 8), listOf(-3f, 1.4f, 5.4f, 5.6f, 8.4f, 20f).map { masCercano(it, seguidos) })

        // Si se eliminó el 5, su lugar se reparte entre los de al lado.
        val sinElQuinto = seguidos - 5
        assertEquals(listOf(4, 6), listOf(4.9f, 5.1f).map { masCercano(it, sinElQuinto) })
    }
}
