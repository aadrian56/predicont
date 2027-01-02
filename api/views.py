"""Vistas de la API (sección 7 del PLAN). La API no calcula: entrega lo que guardó la web."""

from django.db.models import Exists, OuterRef
from rest_framework.exceptions import NotFound
from rest_framework.generics import GenericAPIView, ListAPIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from api.limites import ConLimiteDeIntentos
from api.permisos import AccesoEmpresa
from api.serializers import (
    CrearClaveSerializer,
    DatosEmpresaSerializer,
    EmpresaListaSerializer,
    IniciarSesionSerializer,
    PresupuestoSerializer,
    ProyeccionSerializer,
    ResumenSerializer,
)
from calculos.servicios import MONTOS_PERIODO, serie_total
from core.models import Empresa, Proyeccion
from core.servicios import (
    PRESUPUESTO_PRINCIPAL,
    aviso_resumen,
    confiabilidad_guardada,
    empresas_visibles,
    lineas_venta,
    obtener_historial,
    obtener_precios,
    obtener_tendencia,
    periodos_con_ventas,
    precios_faltantes,
    presupuesto_principal,
    proyeccion_vigente,
    resumen_presupuesto,
    texto_ecuacion,
)


class IniciarSesion(ConLimiteDeIntentos, TokenObtainPairView):
    """POST /api/sesion/: recibe username y password, devuelve access y refresh (HU-18).

    Con más de 5 intentos en un minuto del mismo usuario y desde la misma dirección,
    responde 429 y dice cuánto falta para volver a intentar.
    """

    serializer_class = IniciarSesionSerializer


class RenovarSesion(TokenRefreshView):
    """POST /api/sesion/renovar/: recibe refresh y devuelve access y refresh nuevos (HU-18)."""


class CrearClave(ConLimiteDeIntentos, TokenObtainPairView):
    """POST /api/sesion/clave/: cambia la contraseña temporal por la del usuario (HU-35).

    Recibe username, password (la temporal) y nueva, y devuelve access y refresh.
    Si algo falla no cambia nada: 400 con los motivos en nueva, 401 si el usuario o la
    temporal son incorrectos y 403 si la contraseña ya no es temporal.

    Con más de 5 intentos en un minuto del mismo usuario y desde la misma dirección,
    responde 429 y dice cuánto falta para volver a intentar.
    """

    serializer_class = CrearClaveSerializer


# HU-19 (TI-19.1): empresas, datos y proyección. Solo consulta: AccesoEmpresa ya
# comprobó que la empresa existe y que el usuario puede verla.


def proyeccion_o_404(empresa_id):
    """Proyección vigente del presupuesto principal, o 404 si todavía no hay."""
    presupuesto = presupuesto_principal(Empresa.objects.get(pk=empresa_id))
    proyeccion = proyeccion_vigente(presupuesto) if presupuesto else None
    if proyeccion is None:
        raise NotFound("Esta empresa todavía no tiene una proyección.")
    return proyeccion


class ListaEmpresas(ListAPIView):
    """Empresas que puede ver el usuario, por nombre, y si ya tienen una proyección."""

    serializer_class = EmpresaListaSerializer

    def get_queryset(self):
        vigentes = Proyeccion.objects.filter(
            presupuesto__empresa=OuterRef("pk"),
            presupuesto__nombre=PRESUPUESTO_PRINCIPAL,
            vigente=True,
        )
        # Exists lo resuelve en la misma consulta, sin una más por cada empresa.
        return (
            empresas_visibles(self.request.user)
            .annotate(tiene_proyeccion=Exists(vigentes))
            .order_by("nombre")
        )


def _categorias_con_precios(lineas):
    """Agrupa las líneas de venta por categoría, con el precio donde corresponde."""
    categorias = {}
    for linea in lineas:
        categoria, producto = linea["categoria"], linea["producto"]
        fila = categorias.setdefault(
            categoria.id,
            {"id": categoria.id, "nombre": categoria.nombre, "precio": None, "productos": []},
        )
        if producto is None:
            fila["precio"] = linea["precio"]
        else:
            fila["productos"].append(
                {"id": producto.id, "nombre": producto.nombre, "precio": linea["precio"]}
            )
    return list(categorias.values())


def _historial(presupuesto, lineas):
    """Periodos con las unidades de cada línea. El total es la misma Y de la recta."""
    filas = periodos_con_ventas(presupuesto, lineas)
    totales = serie_total(obtener_historial(presupuesto)["lineas"]) or [0] * len(filas)
    return [
        {
            "numero": fila["periodo"].numero,
            "etiqueta": fila["periodo"].etiqueta,
            "total_unidades": total,
            "lineas": [
                {
                    "categoria_id": linea["categoria"].id,
                    "producto_id": linea["producto"].id if linea["producto"] else None,
                    "nombre": linea["nombre"],
                    "unidades": unidades,
                }
                for linea, unidades in zip(lineas, fila["valores"])
            ],
        }
        for fila, total in zip(filas, totales)
    ]


class DatosEmpresa(GenericAPIView):
    """Categorías, productos, precios e historial de ventas de una empresa."""

    permission_classes = [IsAuthenticated, AccesoEmpresa]
    serializer_class = DatosEmpresaSerializer

    def get(self, request, empresa_id):
        empresa = Empresa.objects.get(pk=empresa_id)
        presupuesto = presupuesto_principal(empresa)
        if presupuesto is None:
            # Solo pasa si la empresa se creó en el admin: no hay precios ni historial.
            lineas = [{**linea, "precio": None} for linea in lineas_venta(empresa)]
            historial = []
        else:
            lineas = obtener_precios(presupuesto)
            historial = _historial(presupuesto, lineas)
        datos = {
            "empresa": empresa,
            "categorias": _categorias_con_precios(lineas),
            "historial": historial,
        }
        return Response(self.get_serializer(datos).data)


class ProyeccionEmpresa(GenericAPIView):
    """Sumatorias, ecuación, confiabilidad, unidades y tendencia de la proyección vigente.

    Si todas las ventas son iguales, r2 va en null y confiabilidad es NO_APLICA.
    Si la proyección no tiene su confiabilidad calculada, los dos van en null: se
    completan al proyectar otra vez en la web.

    tendencia compara lo vendido con lo que marca la recta en cada periodo que
    entró en el cálculo.

    pendiente_recalculo es true si el historial, las categorías o los productos
    cambiaron después de proyectar: se entrega la última proyección guardada.
    """

    permission_classes = [IsAuthenticated, AccesoEmpresa]
    serializer_class = ProyeccionSerializer

    def get(self, request, empresa_id):
        proyeccion = proyeccion_o_404(empresa_id)
        resumen = resumen_presupuesto(proyeccion)
        datos = {
            "empresa_id": empresa_id,
            "fecha_calculo": proyeccion.fecha_calculo,
            "n": proyeccion.n,
            "suma_x": proyeccion.suma_x,
            "suma_y": proyeccion.suma_y,
            "suma_x2": proyeccion.suma_x2,
            "suma_xy": proyeccion.suma_xy,
            "a": proyeccion.a,
            "b": proyeccion.b,
            "ecuacion": texto_ecuacion(proyeccion),
            "r2": proyeccion.r2,
            "confiabilidad": confiabilidad_guardada(proyeccion),
            "pendiente_recalculo": proyeccion.presupuesto.pendiente_recalculo,
            "horizonte": proyeccion.horizonte,
            "periodos": [
                {
                    "numero": periodo["numero"],
                    "etiqueta": periodo["etiqueta"],
                    "unidades": periodo["total"].unidades,
                }
                for periodo in resumen["periodos"]
            ],
            "total_unidades": resumen["totales"]["unidades"],
            "tendencia": obtener_tendencia(proyeccion),
        }
        return Response(self.get_serializer(datos).data)


# HU-19 (TI-19.2): presupuesto y resumen. Los dos salen de resumen_presupuesto, la
# misma función de la pantalla del resumen.

# Texto de cada aviso de aviso_resumen, el mismo de esa pantalla; {} es su detalle.
MENSAJES_AVISO = {
    "sin_reparto": "{}",
    "sin_precio": "Falta el precio de {}.",
    "sin_actualizar": (
        "Esta proyección no tiene todos sus montos calculados. Proyecta otra vez para verlos."
    ),
    "sin_porcentaje": "Falta registrar el porcentaje de contado.",
}


def _lo_que_falta(proyeccion, totales):
    """lineas_sin_precio y mensaje: qué dato falta, o [] y None si no falta nada."""
    falta_porcentaje = proyeccion.presupuesto.porcentaje_contado is None
    aviso, detalle = aviso_resumen(proyeccion, totales, falta_porcentaje)
    return {
        "lineas_sin_precio": precios_faltantes(proyeccion),
        "mensaje": MENSAJES_AVISO[aviso].format(detalle) if aviso else None,
    }


class PresupuestoEmpresa(GenericAPIView):
    """Unidades y montos de cada línea y periodo de la proyección vigente.

    Si falta un dato, los montos que dependen de él van en null y mensaje dice
    cuál es. El contado y el crédito solo van en el total de cada periodo.

    pendiente_recalculo es true si el historial, las categorías o los productos
    cambiaron después de proyectar: se entrega la última proyección guardada.
    """

    permission_classes = [IsAuthenticated, AccesoEmpresa]
    serializer_class = PresupuestoSerializer

    def get(self, request, empresa_id):
        proyeccion = proyeccion_o_404(empresa_id)
        resumen = resumen_presupuesto(proyeccion)
        datos = {
            "empresa_id": empresa_id,
            "fecha_calculo": proyeccion.fecha_calculo,
            "pendiente_recalculo": proyeccion.presupuesto.pendiente_recalculo,
            "porcentaje_contado": proyeccion.presupuesto.porcentaje_contado,
            **_lo_que_falta(proyeccion, resumen["totales"]),
            "periodos": resumen["periodos"],
        }
        return Response(self.get_serializer(datos).data)


class ResumenEmpresa(GenericAPIView):
    """Ecuación, totales, indicadores y controles de cuadre de la proyección vigente.

    Lo que no se puede calcular va en null; si es porque falta un dato, mensaje
    dice cuál. Un control es true solo si cuadra en todos los periodos. r2 y
    confiabilidad son los mismos de proyeccion/, y mensaje no habla de ellos.

    pendiente_recalculo es true si el historial, las categorías o los productos
    cambiaron después de proyectar: se entrega la última proyección guardada.
    """

    permission_classes = [IsAuthenticated, AccesoEmpresa]
    serializer_class = ResumenSerializer

    def get(self, request, empresa_id):
        proyeccion = proyeccion_o_404(empresa_id)
        resumen = resumen_presupuesto(proyeccion)
        datos = {
            "empresa_id": empresa_id,
            "fecha_calculo": proyeccion.fecha_calculo,
            "ecuacion": texto_ecuacion(proyeccion),
            "r2": proyeccion.r2,
            "confiabilidad": confiabilidad_guardada(proyeccion),
            "pendiente_recalculo": proyeccion.presupuesto.pendiente_recalculo,
            **_lo_que_falta(proyeccion, resumen["totales"]),
            "periodos": [
                {
                    "numero": periodo["numero"],
                    "etiqueta": periodo["etiqueta"],
                    "unidades": periodo["total"].unidades,
                    **{campo: getattr(periodo["total"], campo) for campo in MONTOS_PERIODO},
                }
                for periodo in resumen["periodos"]
            ],
            "totales": resumen["totales"],
            "indicadores": resumen["indicadores"],
            "cuadre": resumen["cuadre"],
        }
        return Response(self.get_serializer(datos).data)
