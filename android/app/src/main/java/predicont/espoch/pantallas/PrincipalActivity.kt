package predicont.espoch.pantallas

import android.graphics.Color
import android.os.Bundle
import androidx.activity.SystemBarStyle
import androidx.activity.enableEdgeToEdge
import androidx.appcompat.app.AppCompatActivity
import androidx.core.content.ContextCompat
import androidx.core.view.ViewCompat
import androidx.core.view.WindowInsetsCompat
import androidx.core.view.isVisible
import androidx.core.view.updateLayoutParams
import androidx.core.view.updatePadding
import androidx.lifecycle.asLiveData
import androidx.navigation.fragment.NavHostFragment
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.map
import predicont.espoch.PredicontApp
import predicont.espoch.R
import predicont.espoch.databinding.ActivityPrincipalBinding
import predicont.espoch.datos.EstadoSesion

/** La única actividad de la app. Las pantallas son fragments y se cambian con la navegación. */
class PrincipalActivity : AppCompatActivity() {

    private lateinit var vista: ActivityPrincipalBinding

    override fun onCreate(savedInstanceState: Bundle?) {
        val contenedor = (application as PredicontApp).contenedor
        val sesion = contenedor.sesionRepositorio
        // Sin sesión no se recupera la pantalla en que estaba la app: se empieza por el inicio.
        super.onCreate(savedInstanceState.takeIf { sesion.tokens != null })

        // Íconos claros arriba, sobre la franja grafito, y oscuros abajo, sobre el fondo crema.
        enableEdgeToEdge(
            statusBarStyle = SystemBarStyle.dark(Color.TRANSPARENT),
            navigationBarStyle = SystemBarStyle.light(
                Color.TRANSPARENT,
                ContextCompat.getColor(this, R.color.grafito),
            ),
        )
        vista = ActivityPrincipalBinding.inflate(layoutInflater)
        setContentView(vista.root)
        dejarLugarALasBarras()

        elegirPantalla(sesionAbierta = sesion.tokens != null)
        sesion.estado.map { it is EstadoSesion.Abierta }.distinctUntilChanged().asLiveData()
            .observe(this, ::elegirPantalla)
        contenedor.avisoServidor.demora.asLiveData().observe(this) { vista.avisoServidor.isVisible = it }
    }

    /**
     * Con sesión, la app empieza en "Mis empresas"; sin ella, en el inicio de sesión. Al cambiar, la
     * navegación empieza de nuevo: por eso el atrás sale de la app y no regresa a la anterior.
     */
    private fun elegirPantalla(sesionAbierta: Boolean) {
        val navegacion = vista.contenedorPantallas.getFragment<NavHostFragment>().navController
        val pantallas = navegacion.navInflater.inflate(R.navigation.navegacion)
        pantallas.setStartDestination(if (sesionAbierta) R.id.mis_empresas else R.id.inicio_sesion)
        navegacion.graph = pantallas
    }

    /**
     * Desde Android 15 la app se dibuja detrás de las barras del sistema. Aquí se les deja su lugar
     * una sola vez, y también al teclado, para que ninguna pantalla quede tapada.
     */
    private fun dejarLugarALasBarras() {
        ViewCompat.setOnApplyWindowInsetsListener(vista.root) { raiz, medidas ->
            val barras = medidas.getInsets(
                WindowInsetsCompat.Type.systemBars() or
                    WindowInsetsCompat.Type.displayCutout() or
                    WindowInsetsCompat.Type.ime(),
            )
            vista.franjaEstado.updateLayoutParams { height = barras.top }
            raiz.updatePadding(left = barras.left, right = barras.right, bottom = barras.bottom)
            WindowInsetsCompat.CONSUMED
        }
    }
}
