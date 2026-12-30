package predicont.espoch.pantallas.comun

import android.view.ContextThemeWrapper
import android.view.View
import android.view.View.MeasureSpec
import android.widget.TextView
import androidx.core.view.ViewCompat
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertSame
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import predicont.espoch.R

/** Las vistas no existen en la PC. Que la pantalla baje al abrirlo se comprueba a mano. */
@RunWith(AndroidJUnit4::class)
class PlegableLayoutTest {

    private val telefono = InstrumentationRegistry.getInstrumentation()
    private val contexto = ContextThemeWrapper(telefono.targetContext, R.style.Theme_Predicont)
    private val adentro by lazy { TextView(contexto).apply { minHeight = ALTO } }
    private val plegable by lazy { PlegableLayout(contexto, null).apply { addView(adentro) } }
    private val titulo get() = plegable.findViewById<View>(R.id.plegable_titulo)
    private val contenido get() = plegable.findViewById<View>(R.id.plegable_contenido)

    /** Las vistas solo se pueden usar en el hilo de la pantalla. */
    private fun enPantalla(prueba: () -> Unit) = telefono.runOnMainSync(prueba)

    private fun alto(): Int {
        plegable.measure(MeasureSpec.makeMeasureSpec(ANCHO, MeasureSpec.EXACTLY), MeasureSpec.UNSPECIFIED)
        return plegable.measuredHeight
    }

    private fun estado() = ViewCompat.getStateDescription(titulo)

    @Test
    fun empiezaCerradoYSoloSeVeElTitulo() = enPantalla {
        assertFalse(plegable.abierto)
        assertEquals(View.GONE, contenido.visibility)
        alto()
        assertEquals(titulo.measuredHeight, plegable.measuredHeight)
        assertEquals(contexto.getString(R.string.plegable_cerrado), estado())
    }

    @Test
    fun loQueSeAgregaVaAdentro() = enPantalla {
        assertSame(contenido, adentro.parent)
        assertEquals(2, plegable.childCount) // El título y el lugar del contenido.
    }

    @Test
    fun seAbreYSeCierraAlTocarElTitulo() = enPantalla {
        val cerrado = alto()

        titulo.performClick()
        assertTrue(plegable.abierto)
        assertEquals(cerrado + ALTO, alto())
        assertEquals(contexto.getString(R.string.plegable_abierto), estado())

        titulo.performClick()
        assertFalse(plegable.abierto)
        assertEquals(cerrado, alto())
        assertEquals(contexto.getString(R.string.plegable_cerrado), estado())
    }

    private companion object {
        const val ANCHO = 1000
        const val ALTO = 300
    }
}
