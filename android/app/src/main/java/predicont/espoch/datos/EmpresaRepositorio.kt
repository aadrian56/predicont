package predicont.espoch.datos

import predicont.espoch.datos.remoto.ApiPredicont
import predicont.espoch.datos.remoto.Consultas
import predicont.espoch.datos.remoto.Empresa

class EmpresaRepositorio(private val api: ApiPredicont, private val consultas: Consultas) {

    /** Las empresas que puede ver quien inició sesión. */
    suspend fun empresas(): Respuesta<List<Empresa>> = consultas.consultar { api.empresas() }
}
