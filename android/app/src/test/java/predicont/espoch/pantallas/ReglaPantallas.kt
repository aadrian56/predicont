package predicont.espoch.pantallas

import androidx.arch.core.executor.testing.InstantTaskExecutorRule
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.UnconfinedTestDispatcher
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.setMain
import org.junit.runner.Description

/** Permite probar un ViewModel en la PC, donde no existe el hilo de las pantallas de Android. */
@OptIn(ExperimentalCoroutinesApi::class)
class ReglaPantallas : InstantTaskExecutorRule() {

    private val hilo = UnconfinedTestDispatcher()

    /** Hace pasar el tiempo sin esperar de verdad. */
    fun avanzar(milisegundos: Long) {
        hilo.scheduler.advanceTimeBy(milisegundos)
        hilo.scheduler.runCurrent()
    }

    override fun starting(description: Description) {
        super.starting(description)
        Dispatchers.setMain(hilo)
    }

    override fun finished(description: Description) {
        super.finished(description)
        Dispatchers.resetMain()
    }
}
