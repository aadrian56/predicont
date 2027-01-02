package predicont.espoch.pantallas.graficos

import java.math.BigDecimal
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import predicont.espoch.Caso
import predicont.espoch.Casos
import predicont.espoch.Textos
import predicont.espoch.datos.remoto.Categoria
import predicont.espoch.datos.remoto.DatosEmpresa
import predicont.espoch.datos.remoto.LineaPresupuesto
import predicont.espoch.datos.remoto.Montos
import predicont.espoch.datos.remoto.PeriodoPresupuesto
import predicont.espoch.datos.remoto.Presupuesto
import predicont.espoch.datos.remoto.Producto
import predicont.espoch.pantallas.comun.Texto
import predicont.espoch.pantallas.graficos.Parte.Estado.ELEGIDA
import predicont.espoch.pantallas.graficos.Parte.Estado.EN_COLOR
import predicont.espoch.pantallas.graficos.Parte.Estado.EN_GRIS

/** Qué se dibuja y qué se lee en el círculo (CP-32). Los valores son los de HU-23, sección 1. */
class CirculoTest {

    private val calzado = Casos.empresas[0]
    private val alimentos = Casos.empresas[1]

    private fun circuloDe(
        caso: Caso,
        nombre: String = "Todo",
        enDinero: Boolean = false,
        datos: DatosEmpresa = caso.datos,
        presupuesto: Presupuesto = caso.presupuesto,
    ): Circulo {
        val (categoria, producto) = caso.buscar(nombre)
        val empresa = if (caso == Casos.caso2) alimentos else calzado
        return circulo(empresa, datos, presupuesto, Seleccion(categoria, producto), enDinero)
    }

    /** Una empresa con las categorías A, B, C... y un solo periodo por vender, con estas unidades a 2 USD. */
    private fun inventada(vararg unidades: Long, elegida: Long? = null, enDinero: Boolean = false): Circulo {
        val precio = BigDecimal("2.00")
        val categorias = unidades.indices.map { Categoria(it + 1L, ('A' + it).toString(), emptyList()) }
        val lineas = categorias.zip(unidades.asIterable()) { categoria, cuantas ->
            val brutas = precio * cuantas.toBigDecimal()
            LineaPresupuesto(categoria.id, categoria.nombre, null, null, BigDecimal.ONE, cuantas, brutas, null)
        }
        val total = Montos(unidades.sum(), lineas.sumOf { it.ventasBrutas!! }, null, null, null, null)
        val presupuesto = Presupuesto(null, null, listOf(PeriodoPresupuesto(6, "M6", lineas, total)))
        return circulo(calzado, DatosEmpresa(categorias, emptyList()), presupuesto, Seleccion(elegida), enDinero)
    }

    /** Con cinco categorías nuevas adelante, que todavía no salen: las que ya estaban quedan desde la sexta. */
    private fun conCincoAdelante(datos: DatosEmpresa): DatosEmpresa {
        val nuevas = List(5) { Categoria(90L + it, "Nueva $it", emptyList()) }
        return datos.copy(categorias = nuevas + datos.categorias)
    }

    private fun leer(texto: Texto?) = texto?.let(Textos::leer)

    private fun nombre(parte: Parte) = parte.nombre ?: "Otras"

    /** La lista como se lee: el nombre, el porcentaje y el valor de cada fila. */
    private fun leer(filas: List<Parte>) =
        filas.map { "${nombre(it)}: ${it.porcentaje}, ${it.cantidad}".replace('\u00A0', ' ') }

    private fun centro(circulo: Circulo) = circulo.centro?.run { "$numero $debajo".replace('\u00A0', ' ') }

    /** Todo lo que se lee, para comparar dos empresas que tienen otros id. */
    private fun leer(circulo: Circulo) =
        listOf(leer(circulo.titulo), leer(circulo.frase), centro(circulo)) + leer(circulo.filas)

    private fun estados(partes: List<Parte>) = partes.map { nombre(it) to it.estado }

    // Cuánto es cada una (CP-32)

    @Test
    fun `en unidades`() {
        val caso1 = listOf("Damas: 45 %, 1 782 pares", "Caballeros: 35 %, 1 386 pares", "Niños: 20 %, 792 pares")
        assertEquals(caso1, leer(circuloDe(Casos.caso1).filas))

        val caso2 = listOf(
            "Bebidas: 60 %, 763 unidades",
            "Jugo: 40 %, 508 unidades",
            "Agua: 20 %, 255 unidades",
            "Snacks: 40 %, 507 unidades",
        )
        assertEquals(caso2, leer(circuloDe(Casos.caso2, "Bebidas").filas))
    }

    @Test
    fun `en dinero`() {
        val caso1 = listOf(
            "Damas: 44 %, 67 716,00 USD",
            "Caballeros: 41 %, 62 370,00 USD",
            "Niños: 15 %, 22 176,00 USD",
        )
        assertEquals(caso1, leer(circuloDe(Casos.caso1, enDinero = true).filas))

        val caso2 = listOf(
            "Bebidas: 44 %, 839,00 USD",
            "Jugo: 33 %, 635,00 USD",
            "Agua: 11 %, 204,00 USD",
            "Snacks: 56 %, 1 064,70 USD",
        )
        assertEquals(caso2, leer(circuloDe(Casos.caso2, "Bebidas", enDinero = true).filas))
    }

    @Test
    fun `en el centro va el total o la parte de lo elegido`() {
        val esperados = listOf(
            Triple(Casos.caso1, "Todo", "3 960 pares" to "152 262,00 USD"),
            Triple(Casos.caso1, "Damas", "45 % Damas" to "44 % Damas"),
            Triple(Casos.caso1, "Caballeros", "35 % Caballeros" to "41 % Caballeros"),
            Triple(Casos.caso1, "Niños", "20 % Niños" to "15 % Niños"),
            Triple(Casos.caso2, "Todo", "1 270 unidades" to "1 903,70 USD"),
            Triple(Casos.caso2, "Bebidas", "60 % Bebidas" to "44 % Bebidas"),
            Triple(Casos.caso2, "Jugo", "40 % Jugo" to "33 % Jugo"),
            Triple(Casos.caso2, "Agua", "20 % Agua" to "11 % Agua"),
            Triple(Casos.caso2, "Snacks", "40 % Snacks" to "56 % Snacks"),
        )

        for ((caso, nombre, esperado) in esperados) {
            val leido = centro(circuloDe(caso, nombre)) to centro(circuloDe(caso, nombre, enDinero = true))
            assertEquals(esperado, leido)
        }
    }

    // Qué se lee

    @Test
    fun `con Todo la frase contesta cual va primero`() {
        fun leida(caso: Caso, enDinero: Boolean) = circuloDe(caso, enDinero = enDinero).run { leer(titulo) to leer(frase) }

        val unidades = "¿Qué se venderá más?"
        assertEquals(unidades to "Damas: 45 de cada 100 pares, de junio a agosto.", leida(Casos.caso1, false))
        assertEquals(unidades to "Bebidas: 60 de cada 100 unidades, de T7 a T10.", leida(Casos.caso2, false))

        val dinero = "¿Qué dejará más dinero?"
        assertEquals(dinero to "Damas: 44 de cada 100 USD, de junio a agosto.", leida(Casos.caso1, true))
        assertEquals(dinero to "Snacks: 56 de cada 100 USD, de T7 a T10.", leida(Casos.caso2, true))
    }

    @Test
    fun `con algo elegido la frase dice cuanto aporta`() {
        val damas = circuloDe(Casos.caso1, "Damas")
        assertEquals("¿Cuánto aporta Damas?", leer(damas.titulo))
        assertEquals("45 de cada 100 pares, de junio a agosto.", leer(damas.frase))

        val jugo = circuloDe(Casos.caso2, "Jugo", enDinero = true)
        assertEquals("¿Cuánto aporta Jugo?", leer(jugo.titulo))
        assertEquals("33 de cada 100 USD, de T7 a T10.", leer(jugo.frase))
    }

    @Test
    fun `con un solo periodo por vender no se nombran dos`() {
        val caso = Casos.caso1
        val soloJunio = caso.presupuesto.copy(periodos = caso.presupuesto.periodos.take(1))
        fun frase(nombre: String) = leer(circuloDe(caso, nombre, presupuesto = soloJunio).frase)

        assertEquals("Damas: 45 de cada 100 pares, en junio.", frase("Todo"))
        assertEquals("45 de cada 100 pares, en junio.", frase("Damas"))
    }

    /** La misma que "Resumen" muestra como líder. */
    @Test
    fun `la que deja mas dinero es la categoria lider de la API`() {
        for (caso in listOf(Casos.caso1, Casos.caso2)) {
            val frase = leer(circuloDe(caso, enDinero = true).frase)
            assertEquals(caso.resumen.indicadores.categoriaLider, frase?.substringBefore(":"))
        }
    }

    @Test
    fun `en un empate va primero la que esta antes`() {
        assertEquals("B: 38 de cada 100 pares, en M6.", leer(inventada(30, 50, 50).frase))
    }

    // Qué se dibuja

    @Test
    fun `cada categoria es una parte y lo que no esta elegido queda en gris`() {
        fun partes(nombre: String) = estados(circuloDe(Casos.caso2, nombre).partes)

        assertEquals(listOf("Bebidas" to EN_COLOR, "Snacks" to EN_COLOR), partes("Todo"))
        assertEquals(listOf("Bebidas" to ELEGIDA, "Snacks" to EN_GRIS), partes("Bebidas"))
        assertEquals(listOf("Bebidas" to EN_GRIS, "Snacks" to ELEGIDA), partes("Snacks"))
    }

    @Test
    fun `al elegir un producto su categoria se separa en productos`() {
        val partes = circuloDe(Casos.caso2, "Jugo").partes

        assertEquals(listOf("Jugo" to ELEGIDA, "Agua" to EN_GRIS, "Snacks" to EN_GRIS), estados(partes))
        assertEquals("los productos llevan el color de su categoría", listOf(0, 0, 1), partes.map { it.posicion })
    }

    @Test
    fun `las partes suman el total`() {
        val casos = mapOf(
            Casos.caso1 to listOf("Todo", "Damas", "Caballeros", "Niños"),
            Casos.caso2 to listOf("Todo", "Bebidas", "Jugo", "Agua", "Snacks"),
        )
        val totales = mapOf(Casos.caso1 to ("3960" to "152262.00"), Casos.caso2 to ("1270" to "1903.70"))

        for ((caso, nombres) in casos) {
            for (nombre in nombres) {
                val (unidades, dinero) = totales.getValue(caso)
                fun suma(enDinero: Boolean) = circuloDe(caso, nombre, enDinero).partes.sumOf { it.valor }
                assertEquals(nombre, BigDecimal(unidades), suma(enDinero = false))
                assertEquals(nombre, BigDecimal(dinero), suma(enDinero = true))
            }
        }
    }

    @Test
    fun `los productos salen debajo de su categoria solo si esta elegida`() {
        fun filas(nombre: String) =
            circuloDe(Casos.caso2, nombre).filas.map { nombre(it) + if (it.estado == ELEGIDA) " elegida" else "" }

        assertEquals(listOf("Bebidas", "Snacks"), filas("Todo"))
        assertEquals(listOf("Bebidas elegida", "Jugo", "Agua", "Snacks"), filas("Bebidas"))
        assertEquals(listOf("Bebidas", "Jugo elegida", "Agua", "Snacks"), filas("Jugo"))
        assertEquals(listOf("Bebidas", "Snacks elegida"), filas("Snacks"))
    }

    // Más de cinco categorías

    @Test
    fun `desde la sexta van juntas como Otras`() {
        val siete = inventada(10, 20, 30, 40, 50, 60, 70)
        val esperadas = listOf(
            "A: 4 %, 10 pares",
            "B: 7 %, 20 pares",
            "C: 11 %, 30 pares",
            "D: 14 %, 40 pares",
            "E: 18 %, 50 pares",
            "Otras: 46 %, 130 pares",
        )
        assertEquals(esperadas, leer(siete.filas))
        assertEquals(siete.filas, siete.partes)
        assertEquals((0..5).toList(), siete.partes.map { it.posicion })
        assertEquals("no se puede elegir", null, siete.partes.last().categoriaId)

        assertEquals("Otras: 29 %, 60 pares", leer(inventada(10, 20, 30, 40, 50, 60).filas).last())
        assertEquals("E: 33 %, 50 pares", leer(inventada(10, 20, 30, 40, 50).filas).last())
    }

    @Test
    fun `la elegida de Otras sale aparte`() {
        val siete = inventada(10, 20, 30, 40, 50, 60, 70, elegida = 7)
        assertEquals(listOf("G: 25 %, 70 pares", "Otras: 21 %, 60 pares"), leer(siete.filas).takeLast(2))
        assertEquals(listOf("G" to ELEGIDA, "Otras" to EN_GRIS), estados(siete.partes).takeLast(2))
        assertEquals("25 % G", centro(siete))

        val seis = inventada(10, 20, 30, 40, 50, 60, elegida = 6)
        assertEquals("sin ninguna más, no hay Otras", listOf("A", "B", "C", "D", "E", "F"), seis.filas.map(::nombre))
    }

    @Test
    fun `una de Otras tambien puede ir primero en la frase`() {
        assertEquals("G: 56 de cada 100 pares, en M6.", leer(inventada(10, 10, 10, 10, 10, 20, 90).frase))
    }

    @Test
    fun `una de Otras tambien se separa en sus productos`() {
        val caso = Casos.caso2
        val jugo = circuloDe(caso, "Jugo", datos = conCincoAdelante(caso.datos))

        assertEquals(listOf("Jugo" to ELEGIDA, "Agua" to EN_GRIS, "Otras" to EN_GRIS), estados(jugo.partes))
        assertEquals(listOf("Bebidas", "Jugo", "Agua", "Otras"), jugo.filas.map(::nombre))
        assertEquals(listOf(5, 5, 5), jugo.partes.map { it.posicion })
    }

    // Un 0 o un dato que falta

    @Test
    fun `una categoria en 0 sale en la lista y no en el circulo`() {
        val todo = inventada(60, 0, 40)
        assertEquals(listOf("A: 60 %, 60 pares", "B: 0 %, 0 pares", "C: 40 %, 40 pares"), leer(todo.filas))
        assertEquals(listOf("A" to EN_COLOR, "C" to EN_COLOR), estados(todo.partes))

        val elegida = inventada(60, 0, 40, elegida = 2)
        assertEquals(listOf("A" to EN_GRIS, "C" to EN_GRIS), estados(elegida.partes))
        assertEquals("0 % B", centro(elegida))
        assertEquals("0 de cada 100 pares, en M6.", leer(elegida.frase))
    }

    /** CP-05, con un solo periodo por vender. */
    @Test
    fun `con un total de 0 no hay que repartir`() {
        for (enDinero in listOf(false, true)) {
            val circulo = inventada(0, 0, enDinero = enDinero)
            assertEquals("No hay ventas que repartir.", leer(circulo.aviso))
            assertEquals(Circulo(circulo.titulo, aviso = circulo.aviso), circulo)
        }
    }

    /** CP-20 */
    @Test
    fun `sin un precio el dinero dice cual falta y las unidades no cambian`() {
        val caso = Casos.caso1SinPrecio
        for (nombre in listOf("Todo", "Damas", "Niños")) {
            assertEquals(leer(circuloDe(Casos.caso1, nombre)), leer(circuloDe(caso, nombre)))

            val dinero = circuloDe(caso, nombre, enDinero = true)
            assertEquals("Falta el precio de Niños.", leer(dinero.aviso))
            assertEquals(Circulo(circuloDe(Casos.caso1, nombre, enDinero = true).titulo, aviso = dinero.aviso), dinero)
        }
    }

    @Test
    fun `que falte el porcentaje de contado no cambia nada`() {
        val caso = Casos.caso1
        val sinContado = caso.presupuesto.copy(porcentajeContado = null, mensaje = "Falta el porcentaje de contado.")
        for (enDinero in listOf(false, true)) {
            assertEquals(circuloDe(caso, enDinero = enDinero), circuloDe(caso, enDinero = enDinero, presupuesto = sinContado))
        }
    }

    @Test
    fun `lo que se agrego despues de proyectar no sale`() {
        val caso = Casos.caso2
        val (bebidas, snacks) = caso.datos.categorias
        val conProducto = bebidas.copy(productos = bebidas.productos + Producto(98, "Té"))
        val datos = caso.datos.copy(categorias = listOf(conProducto, snacks, Categoria(99, "Dulces", emptyList())))

        for (nombre in listOf("Todo", "Bebidas", "Jugo")) {
            assertEquals(circuloDe(caso, nombre), circuloDe(caso, nombre, datos = datos))
        }
    }

    /** CP-34 */
    @Test
    fun `lo registrado despues de proyectar no cambia el circulo`() {
        for (nombre in listOf("Todo", "Damas")) {
            assertEquals(circuloDe(Casos.caso1, nombre), circuloDe(Casos.caso1ConJunio, nombre))
            assertEquals(circuloDe(Casos.caso1, nombre, true), circuloDe(Casos.caso1ConJunio, nombre, true))
        }
    }

    // El lugar de la lista

    @Test
    fun `el lugar de la lista se decide con todas las filas que puede llevar`() {
        val caso = Casos.caso2
        val filas = leer(todasLasFilas(alimentos, caso.datos, caso.presupuesto)).toSet()
        val enUnidades = leer(circuloDe(caso, "Bebidas").filas)
        val enDinero = leer(circuloDe(caso, "Bebidas", enDinero = true).filas)

        assertEquals((enUnidades + enDinero).toSet(), filas)
    }

    @Test
    fun `el lugar de la lista cuenta tambien la fila de Otras`() {
        val caso = Casos.caso2
        val filas = leer(todasLasFilas(alimentos, conCincoAdelante(caso.datos), caso.presupuesto))

        assertTrue("Otras: 100 %, 1 270 unidades" in filas)
    }

    @Test
    fun `sin un precio el lugar de la lista se decide con las unidades`() {
        val caso = Casos.caso1SinPrecio
        val filas = leer(todasLasFilas(calzado, caso.datos, caso.presupuesto)).toSet()

        assertEquals(leer(circuloDe(caso).filas).toSet(), filas)
    }
}
