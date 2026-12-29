package predicont.espoch.datos

import predicont.espoch.datos.remoto.ApiPredicont
import predicont.espoch.datos.remoto.Consultas
import predicont.espoch.datos.remoto.DatosEmpresa
import predicont.espoch.datos.remoto.Empresa
import predicont.espoch.datos.remoto.Presupuesto
import predicont.espoch.datos.remoto.Proyeccion
import predicont.espoch.datos.remoto.Resumen

/** Todo lo que la app sabe de las empresas pasa por aquí. */
class EmpresaRepositorio(private val api: ApiPredicont, private val consultas: Consultas) {

    /** Las empresas que puede ver quien inició sesión. */
    suspend fun empresas(): Respuesta<List<Empresa>> = consultas.consultar { api.empresas() }

    suspend fun resumen(id: Long): Respuesta<Resumen> = consultas.consultar { api.resumen(id) }

    suspend fun presupuesto(id: Long): Respuesta<Presupuesto> = consultas.consultar { api.presupuesto(id) }

    suspend fun datos(id: Long): Respuesta<DatosEmpresa> = consultas.consultar { api.datos(id) }

    suspend fun proyeccion(id: Long): Respuesta<Proyeccion> = consultas.consultar { api.proyeccion(id) }
}
