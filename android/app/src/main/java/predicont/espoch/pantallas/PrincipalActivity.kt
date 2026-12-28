package predicont.espoch.pantallas

import android.graphics.Color
import android.os.Bundle
import androidx.activity.SystemBarStyle
import androidx.activity.enableEdgeToEdge
import androidx.appcompat.app.AppCompatActivity
import androidx.core.content.ContextCompat
import androidx.core.view.ViewCompat
import androidx.core.view.WindowInsetsCompat
import androidx.core.view.updateLayoutParams
import androidx.core.view.updatePadding
import predicont.espoch.R
import predicont.espoch.databinding.ActivityPrincipalBinding

/** La única actividad de la app. Las pantallas son fragments y se cambian con la navegación. */
class PrincipalActivity : AppCompatActivity() {

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        // Íconos claros arriba, sobre la franja grafito, y oscuros abajo, sobre el fondo crema.
        enableEdgeToEdge(
            statusBarStyle = SystemBarStyle.dark(Color.TRANSPARENT),
            navigationBarStyle = SystemBarStyle.light(
                Color.TRANSPARENT,
                ContextCompat.getColor(this, R.color.grafito),
            ),
        )
        val vista = ActivityPrincipalBinding.inflate(layoutInflater)
        setContentView(vista.root)

        // Desde Android 15 la app se dibuja detrás de las barras del sistema. Aquí se les deja su
        // lugar una sola vez, para que ninguna pantalla quede tapada.
        ViewCompat.setOnApplyWindowInsetsListener(vista.root) { raiz, medidas ->
            val barras = medidas.getInsets(
                WindowInsetsCompat.Type.systemBars() or WindowInsetsCompat.Type.displayCutout(),
            )
            vista.franjaEstado.updateLayoutParams { height = barras.top }
            raiz.updatePadding(left = barras.left, right = barras.right, bottom = barras.bottom)
            WindowInsetsCompat.CONSUMED
        }
    }
}
