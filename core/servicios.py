"""Servicios de core: leen y guardan datos con los modelos.

La lógica que necesitan por igual la web y la futura API va aquí, para que
no se copie. El cálculo no se hace aquí: se llama a calculos (regla 3.3).
"""

import secrets
import string
from contextlib import contextmanager
from decimal import ROUND_HALF_UP, Decimal

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ObjectDoesNotExist, ValidationError
from django.db import DataError, transaction
from django.db.models import Exists, Max, OuterRef, Sum, prefetch_related_objects

from calculos.servicios import (
    CUATRO_DECIMALES,
    MINIMO_PERIODOS,
    MONTOS_PERIODO,
    HistorialInvalido,
    LineaReparto,
    ParticipacionInvalida,
    PrecioFaltante,
    aplicar_descuentos,
    calcular_participacion,
    comparar_disponibilidad,
    contado_credito,
    controles_cuadre,
    distribuir,
    etiquetas_siguientes,
    indicadores,
    proyectar,
    proyeccion_valida,
    redondear_unidades,
    serie_total,
    validar_historial,
    validar_participacion_manual,
    valores_tendencia,
    ventas_brutas,
)

from .models import (
    Categoria,
    DescuentoLinea,
    DetalleProyeccion,
    Disponibilidad,
    Empresa,
    ParticipacionManual,
    PeriodoHistorico,
    PrecioLinea,
    Presupuesto,
    Producto,
    PerfilUsuario,
    Proyeccion,
    Rol,
    UsuarioEmpresa,
    VentaHistorica,
)


# Código de PostgreSQL para un número que no entra en su campo (F-H4).
NUMERO_FUERA_DE_RANGO = "22003"


class CifrasDemasiadoGrandes(ValueError):
    """Un número de la proyección no entra en su campo de la base (F-H4 y F-H5)."""


@contextmanager
def _avisar_cifras_grandes():
    """Convierte el error de PostgreSQL por un número fuera de rango en CifrasDemasiadoGrandes.

    Los demás errores de datos siguen igual. Va por fuera de transaction.atomic(),
    para que los cambios ya estén deshechos cuando llega la excepción.
    """
    try:
        yield
    except DataError as error:
        if getattr(error.__cause__, "sqlstate", None) != NUMERO_FUERA_DE_RANGO:
            raise
        raise CifrasDemasiadoGrandes("Hay cifras demasiado grandes para guardarlas.") from error


# Participación (HU-12, TI-12.1).


def _nombre_linea(categoria, producto):
    return f"{categoria.nombre} / {producto.nombre}" if producto else categoria.nombre


def _lineas(presupuesto):
    """Categorías de la empresa en su orden, cada una con sus productos y totales.

    Devuelve una lista de (categoria, unidades_de_la_categoria, [(producto, unidades)]).
    Las unidades salen de sumar todo el historial del presupuesto, con una sola
    consulta agrupada por categoría y producto.
    """
    totales = {
        (fila["categoria"], fila["producto"]): fila["total"] or 0
        for fila in VentaHistorica.objects.filter(periodo__presupuesto=presupuesto)
        .values("categoria", "producto")
        .annotate(total=Sum("unidades"))
    }
    lineas = []
    categorias = presupuesto.empresa.categorias.prefetch_related("productos")
    for categoria in categorias:
        productos = [
            (producto, totales.get((categoria.id, producto.id), 0))
            for producto in categoria.productos.all()
        ]
        if productos:
            unidades = sum(total for _, total in productos)
        else:
            unidades = totales.get((categoria.id, None), 0)
        lineas.append((categoria, unidades, productos))
    return lineas


def obtener_participacion(presupuesto):
    """Participación de las categorías y de los productos, lista para mostrar.

    Devuelve una lista de categorías en orden. Cada una es un diccionario con
    categoria, unidades, unidades_grupo, participacion, origen y productos;
    productos tiene el mismo formato (con producto en vez de categoria) y
    unidades_grupo es el total de su categoría. En modo CALCULADA usa
    calcular_participacion; en modo MANUAL lee ParticipacionManual.
    Lanza ParticipacionInvalida con el motivo si no se puede obtener.
    """
    lineas = _lineas(presupuesto)
    origen = presupuesto.modo_participacion
    total_empresa = sum(unidades for _, unidades, _ in lineas)

    if origen == Presupuesto.ModoParticipacion.MANUAL:
        manuales = {
            (fila.categoria_id, fila.producto_id): fila.porcentaje
            for fila in presupuesto.participaciones_manuales.all()
        }

        def buscar(categoria, producto=None):
            clave = (categoria.id, producto.id if producto else None)
            if clave not in manuales:
                raise ParticipacionInvalida(
                    "Falta el porcentaje manual de "
                    f"«{_nombre_linea(categoria, producto)}»."
                )
            return manuales[clave]

        partes_categorias = [buscar(categoria) for categoria, _, _ in lineas]
    else:
        partes_categorias = calcular_participacion(
            [unidades for _, unidades, _ in lineas]
        )

    resultado = []
    for (categoria, unidades, productos), parte in zip(lineas, partes_categorias):
        if not productos:
            partes_productos = []
        elif origen == Presupuesto.ModoParticipacion.MANUAL:
            partes_productos = [buscar(categoria, producto) for producto, _ in productos]
        else:
            partes_productos = calcular_participacion([total for _, total in productos])

        resultado.append(
            {
                "categoria": categoria,
                "unidades": unidades,
                "unidades_grupo": total_empresa,
                "participacion": parte,
                "origen": origen,
                "productos": [
                    {
                        "producto": producto,
                        "unidades": total,
                        "unidades_grupo": unidades,
                        "participacion": parte_producto,
                        "origen": origen,
                    }
                    for (producto, total), parte_producto in zip(productos, partes_productos)
                ],
            }
        )
    return resultado


def guardar_participacion_manual(presupuesto, porcentajes):
    """Guarda la participación manual y pone el presupuesto en modo MANUAL.

    porcentajes va de (categoria_id, producto_id o None) a la fracción
    (0,4500 = 45 %). Debe haber una fracción por cada categoría y una por cada
    producto de la empresa, con 4 decimales como máximo; las categorías deben
    sumar 1 y los productos de cada categoría también. Si algo no cumple,
    lanza ParticipacionInvalida y no cambia nada. Lo mismo pasa si hay una
    proyección vigente y con estos porcentajes no se puede repartir (HU-13).
    Si un monto no entra en la base, lanza CifrasDemasiadoGrandes y tampoco
    cambia nada (F-H5).
    """
    lineas = _lineas(presupuesto)
    esperadas = {}
    for categoria, _, productos in lineas:
        esperadas[(categoria.id, None)] = (categoria, None)
        for producto, _ in productos:
            esperadas[(categoria.id, producto.id)] = (categoria, producto)

    faltan = [clave for clave in esperadas if clave not in porcentajes]
    if faltan:
        categoria, producto = esperadas[faltan[0]]
        raise ParticipacionInvalida(
            f"Falta el porcentaje de «{_nombre_linea(categoria, producto)}»."
        )
    if any(clave not in esperadas for clave in porcentajes):
        raise ParticipacionInvalida(
            "Hay porcentajes de líneas que no son de esta empresa."
        )

    fracciones = {clave: Decimal(valor) for clave, valor in porcentajes.items()}
    for clave, valor in fracciones.items():
        if valor != valor.quantize(CUATRO_DECIMALES):
            categoria, producto = esperadas[clave]
            raise ParticipacionInvalida(
                f"El porcentaje de «{_nombre_linea(categoria, producto)}» "
                "tiene más de 2 decimales."
            )

    validar_participacion_manual(
        [fracciones[(categoria.id, None)] for categoria, _, _ in lineas]
    )
    for categoria, _, productos in lineas:
        if productos:
            try:
                validar_participacion_manual(
                    [fracciones[(categoria.id, producto.id)] for producto, _ in productos]
                )
            except ParticipacionInvalida as error:
                raise ParticipacionInvalida(
                    f"Productos de «{categoria.nombre}»: {error}"
                ) from error

    with (
        _avisar_cifras_grandes(),
        _conservar_modo_si_falla(presupuesto),
        transaction.atomic(),
    ):
        presupuesto.participaciones_manuales.all().delete()
        ParticipacionManual.objects.bulk_create(
            ParticipacionManual(
                presupuesto=presupuesto,
                categoria=esperadas[clave][0],
                producto=esperadas[clave][1],
                porcentaje=valor,
            )
            for clave, valor in fracciones.items()
        )
        presupuesto.modo_participacion = Presupuesto.ModoParticipacion.MANUAL
        presupuesto.save(update_fields=["modo_participacion", "actualizado_en"])
        recalcular_presupuesto(presupuesto, repartir=True)


@contextmanager
def _conservar_modo_si_falla(presupuesto):
    """Si algo falla, el objeto en memoria vuelve a su modo anterior.

    transaction.atomic() solo deshace la base de datos, y la pantalla vuelve
    a usar el mismo objeto para mostrar la participación.
    """
    modo_anterior = presupuesto.modo_participacion
    try:
        yield
    except Exception:
        presupuesto.modo_participacion = modo_anterior
        raise


def cambiar_modo_participacion(presupuesto, modo):
    """Cambia entre CALCULADA y MANUAL y vuelve a repartir la proyección vigente.

    Sin proyección vigente solo cambia el modo. Si con el modo nuevo no se
    puede repartir, lanza ParticipacionInvalida con el motivo y no cambia nada.
    Si un monto no entra en la base, lanza CifrasDemasiadoGrandes y tampoco
    cambia nada (F-H5).
    """
    with (
        _avisar_cifras_grandes(),
        _conservar_modo_si_falla(presupuesto),
        transaction.atomic(),
    ):
        presupuesto.modo_participacion = modo
        presupuesto.save(update_fields=["modo_participacion", "actualizado_en"])
        recalcular_presupuesto(presupuesto, repartir=True)


# Proyección (HU-09, TI-09.1).

SEIS_DECIMALES = Decimal("0.000001")
OCHO_DECIMALES = Decimal("0.00000001")
PARTICIPACION_TOTAL = Decimal("1.0000")


def _redondear(valor, decimales):
    return valor.quantize(decimales, rounding=ROUND_HALF_UP)


def guardar_proyeccion(presupuesto, recta, resultado_r2, valores, usuario):
    """Guarda una proyección válida como la vigente del presupuesto.

    Todo ocurre dentro de transaction.atomic(): si cualquier paso falla, no
    queda ningún cambio. Si no hay valores o alguno es negativo, lanza
    ValueError y no guarda nada (una proyección con negativos no se guarda).
    Si una unidad, una sumatoria o un monto no entra en la base, lanza
    CifrasDemasiadoGrandes y tampoco guarda nada (F-H4).

    Este es el único lugar donde se redondean a y b (a 8 decimales) y las
    sumatorias (a 6): solo para guardarlos, porque las unidades ya se
    calcularon con todos los decimales en proyectar.

    resultado_r2 es lo que devuelve calcular_r2 (HU-11). El R² se guarda con
    6 decimales, o vacío si no aplica. El nivel se guarda tal como llega: ya
    se decidió con el R² sin redondear.

    Guarda la fila del total de cada periodo (sin categoría ni producto,
    participación 1.0000) y después las filas por línea (HU-13). Si no se
    puede repartir, la proyección queda solo con los totales (D-A4);
    motivo_sin_reparto dice por qué. También guarda cuánto falta en cada
    periodo si hay disponibilidad registrada (HU-28).

    Es la confirmación del recálculo: el único lugar que quita la marca
    pendiente_recalculo (HU-31).
    """
    with _avisar_cifras_grandes(), transaction.atomic():
        if not valores or not proyeccion_valida(valores):
            raise ValueError("Una proyección con valores negativos no se guarda.")

        presupuesto.proyecciones.filter(vigente=True).update(vigente=False)
        proyeccion = Proyeccion.objects.create(
            presupuesto=presupuesto,
            creado_por=usuario,
            n=recta.n,
            suma_x=_redondear(recta.suma_x, SEIS_DECIMALES),
            suma_y=_redondear(recta.suma_y, SEIS_DECIMALES),
            suma_x2=_redondear(recta.suma_x2, SEIS_DECIMALES),
            suma_xy=_redondear(recta.suma_xy, SEIS_DECIMALES),
            a=_redondear(recta.a, OCHO_DECIMALES),
            b=_redondear(recta.b, OCHO_DECIMALES),
            r2=(
                None if resultado_r2.r2 is None
                else _redondear(resultado_r2.r2, SEIS_DECIMALES)
            ),
            confiabilidad=resultado_r2.confiabilidad,
            horizonte=len(valores),
            vigente=True,
        )
        DetalleProyeccion.objects.bulk_create(
            DetalleProyeccion(
                proyeccion=proyeccion,
                numero_periodo=valor.numero,
                etiqueta=valor.etiqueta,
                categoria=None,
                producto=None,
                participacion=PARTICIPACION_TOTAL,
                unidades=valor.unidades,
            )
            for valor in valores
        )
        # Antes de repartir: si el reparto falla, lo que falta ya quedó guardado (HU-28).
        _actualizar_faltante(presupuesto, proyeccion)
        try:
            recalcular_presupuesto(presupuesto, repartir=True)
        except ParticipacionInvalida:
            pass
        presupuesto.pendiente_recalculo = False
        presupuesto.save(update_fields=["pendiente_recalculo", "actualizado_en"])
    return proyeccion


# Proyección pendiente de recalcular (HU-31, TI-31.1).


def _marcar_pendiente(presupuestos):
    """Marca los presupuestos con proyección vigente: hay que proyectar otra vez.

    presupuestos es una consulta. La llaman los servicios que cambian el historial
    o las líneas, en la misma transacción del cambio. No toca la proyección
    guardada, que se sigue viendo como último resultado. Actualiza la base, no
    los objetos que ya están en memoria.
    """
    presupuestos.filter(proyecciones__vigente=True).update(pendiente_recalculo=True)


# R² de la proyección guardada (HU-11, TI-11.2).


def confiabilidad_guardada(proyeccion):
    """Nivel de confiabilidad de la proyección, o None si es anterior a HU-11.

    Una proyección anterior y una que no aplica están guardadas igual: r2
    vacío y NO_APLICA. Las distingue la b: si el R² no aplica, todas las
    ventas son iguales y la b es 0. Lo usan el resumen y la API.
    """
    if proyeccion.r2 is None and proyeccion.b != 0:
        return None
    return proyeccion.confiabilidad


def obtener_tendencia(proyeccion):
    """Lo vendido y lo que marca la recta en cada periodo que entró en el cálculo.

    Devuelve una lista de diccionarios con numero, etiqueta, unidades y
    tendencia (entera; puede ser negativa). La recta es la guardada: a, b y n.
    Los nombres y las unidades son los del historial de hoy. Cada periodo se
    busca por su número: uno agregado después de proyectar no entra, y uno
    eliminado no aparece ni corre a los demás.
    """
    return _armar_tendencia(proyeccion, obtener_historial(proyeccion.presupuesto))


def _armar_tendencia(proyeccion, historial):
    """Las filas de obtener_tendencia, con el historial ya leído. No consulta la base."""
    recta = dict(
        enumerate(valores_tendencia(proyeccion.a, proyeccion.b, proyeccion.n), start=1)
    )
    return [
        {
            "numero": numero,
            "etiqueta": etiqueta,
            "unidades": unidades,
            "tendencia": redondear_unidades(recta[numero]),
        }
        for numero, etiqueta, unidades in zip(
            historial["numeros"], historial["etiquetas"], serie_total(historial["lineas"])
        )
        if numero in recta
    ]


# Datos del gráfico de tendencia (HU-10, TI-10.1).


def obtener_grafico(proyeccion):
    """Una fila por periodo, del primero vendido al último proyectado.

    Devuelve una lista de diccionarios con numero, etiqueta, real, recta y
    proyectado. La recta es la guardada: está en todas las filas, en Decimal y
    sin redondear. real sale del historial de hoy y es None en los proyectados;
    proyectado es lo guardado y es None en los vendidos. Un periodo eliminado
    después de proyectar conserva su lugar, solo con la recta.
    """
    historial = obtener_historial(proyeccion.presupuesto)
    return _armar_grafico(proyeccion, historial, _filas_totales(proyeccion))


def _armar_grafico(proyeccion, historial, totales):
    """Las filas de obtener_grafico, con el historial y los totales de la proyección ya leídos."""
    vendidos = {fila["numero"]: fila for fila in _armar_tendencia(proyeccion, historial)}
    proyectados = {fila.numero_periodo: fila for fila in totales}
    recta = valores_tendencia(
        proyeccion.a, proyeccion.b, proyeccion.n + proyeccion.horizonte
    )
    filas = []
    for numero, valor in enumerate(recta, start=1):
        fila = {
            "numero": numero,
            "etiqueta": None,
            "real": None,
            "recta": valor,
            "proyectado": None,
        }
        if numero in vendidos:
            fila["etiqueta"] = vendidos[numero]["etiqueta"]
            fila["real"] = vendidos[numero]["unidades"]
        elif numero in proyectados:
            fila["etiqueta"] = proyectados[numero].etiqueta
            fila["proyectado"] = proyectados[numero].unidades
        filas.append(fila)
    return filas


# Valores de referencia (HU-34, TI-34.1).

# a_referencia y b_referencia admiten 10 cifras enteras en la base.
LIMITE_REFERENCIA = Decimal("1E10")


def _error_referencia(valor):
    """Por qué no se acepta un valor de referencia; None si está bien."""
    if not valor.is_finite():
        return "Escribe un número."
    # Antes que los decimales: quantize falla con un número demasiado grande.
    if abs(valor) >= LIMITE_REFERENCIA:
        return "El número es demasiado grande."
    if valor != valor.quantize(CUATRO_DECIMALES):
        return "El valor admite como máximo 4 decimales."
    return None


def guardar_valores_referencia(presupuesto, a, b):
    """Guarda la a y la b con las que se compara la proyección oficial.

    Recibe dos Decimal, o None en los dos para quitarlos; un 0 es un valor. Si
    falta uno, tiene más de 4 decimales o no entra en la base, lanza
    ValidationError, con el mensaje en el campo que toca, y no guarda nada.

    No proyecta, no recalcula y no cambia pendiente_recalculo: lo oficial sigue
    igual.
    """
    valores = {"a_referencia": a, "b_referencia": b}
    escritos = [valor for valor in valores.values() if valor is not None]
    errores = {}
    for campo, valor in valores.items():
        if valor is not None:
            motivo = _error_referencia(valor)
        else:
            motivo = "Escribe los dos valores, o deja los dos vacíos." if escritos else None
        if motivo:
            errores[campo] = motivo
    if errores:
        raise ValidationError(errores)

    presupuesto.a_referencia = a
    presupuesto.b_referencia = b
    presupuesto.save(update_fields=["a_referencia", "b_referencia", "actualizado_en"])


def obtener_proyeccion_referencia(proyeccion):
    """La proyección con los valores de referencia, al lado de la oficial.

    Devuelve None si falta la a o la b. Si no, un diccionario con filas
    (numero, etiqueta, oficial, referencia y diferencia de cada periodo),
    total_oficial, total_referencia y total_diferencia. La diferencia es la
    referencia menos la oficial. Los negativos van tal cual.

    Usa los periodos de la proyección guardada, no el historial de hoy: así
    coinciden aunque el historial haya cambiado. No guarda nada.
    """
    a = proyeccion.presupuesto.a_referencia
    b = proyeccion.presupuesto.b_referencia
    if a is None or b is None:
        return None
    unidades = {
        valor.numero: valor.unidades
        for valor in proyectar(a, b, proyeccion.n, proyeccion.horizonte)
    }
    filas = [
        {
            "numero": total.numero_periodo,
            "etiqueta": total.etiqueta,
            "oficial": total.unidades,
            "referencia": unidades[total.numero_periodo],
            "diferencia": unidades[total.numero_periodo] - total.unidades,
        }
        for total in _filas_totales(proyeccion)
    ]
    return {
        "filas": filas,
        **{
            f"total_{campo}": sum(fila[campo] for fila in filas)
            for campo in ("oficial", "referencia", "diferencia")
        },
    }


# Distribución por línea y recálculo (HU-13, TI-13.2).


def proyeccion_vigente(presupuesto):
    """La proyección vigente del presupuesto, o None si todavía no hay."""
    return (
        presupuesto.proyecciones.filter(vigente=True).order_by("-fecha_calculo", "-id").first()
    )


def _filas_totales(proyeccion):
    return proyeccion.detalles.filter(categoria__isnull=True).order_by("numero_periodo")


def _filas_por_linea(presupuesto, proyeccion):
    """Filas de DetalleProyeccion de cada línea y periodo, sin guardarlas.

    Reparte con distribuir el total guardado de cada periodo. Una categoría
    con productos no tiene fila propia. Lanza ParticipacionInvalida con el
    motivo si no se puede repartir.
    """
    participacion = obtener_participacion(presupuesto)
    lineas = [
        LineaReparto(
            nombre=dato["categoria"].nombre,
            participacion=dato["participacion"],
            unidades_vendidas=dato["unidades"],
            productos=[
                LineaReparto(
                    nombre=producto["producto"].nombre,
                    participacion=producto["participacion"],
                    unidades_vendidas=producto["unidades"],
                )
                for producto in dato["productos"]
            ],
        )
        for dato in participacion
    ]
    calculada = presupuesto.modo_participacion == Presupuesto.ModoParticipacion.CALCULADA

    filas = []
    for total in _filas_totales(proyeccion):
        reparto = distribuir(total.unidades, lineas, calculada)
        for dato, (unidades, unidades_productos) in zip(participacion, reparto):
            if dato["productos"]:
                partes = [
                    (producto["producto"], producto["participacion"], valor)
                    for producto, valor in zip(dato["productos"], unidades_productos)
                ]
            else:
                partes = [(None, dato["participacion"], unidades)]
            filas.extend(
                DetalleProyeccion(
                    proyeccion=proyeccion,
                    numero_periodo=total.numero_periodo,
                    etiqueta=total.etiqueta,
                    categoria=dato["categoria"],
                    producto=producto,
                    participacion=parte,
                    unidades=valor,
                )
                for producto, parte, valor in partes
            )
    return filas


def recalcular_presupuesto(presupuesto, repartir=False):
    """Servicio único de recálculo de la proyección vigente (sección 5 del PLAN).

    Sin proyección vigente no hace nada. Con repartir=True (cambió la
    participación) reemplaza las filas por línea; si no, conserva las unidades
    guardadas. Los totales por periodo no cambian nunca. Si no se puede
    repartir, lanza ParticipacionInvalida y no cambia nada.
    """
    with transaction.atomic():
        proyeccion = proyeccion_vigente(presupuesto)
        if proyeccion is None:
            return
        if repartir:
            filas = _filas_por_linea(presupuesto, proyeccion)
            proyeccion.detalles.filter(categoria__isnull=False).delete()
            DetalleProyeccion.objects.bulk_create(filas)
        _calcular_ventas_brutas(presupuesto, proyeccion)
        _calcular_descuentos(presupuesto, proyeccion)
        _calcular_contado_credito(presupuesto, proyeccion)


def _filas_por_linea_guardadas(proyeccion):
    """Filas por línea de la proyección, en el orden de las categorías y los productos."""
    return (
        proyeccion.detalles.filter(categoria__isnull=False)
        .select_related("categoria", "producto")
        .order_by("categoria__orden", "categoria_id", "producto__orden", "producto_id", "numero_periodo")
    )


def _calcular_ventas_brutas(presupuesto, proyeccion):
    """Paso 9 (HU-14, TI-14.2): ventas brutas de las filas guardadas de la proyección.

    Usa las unidades por línea ya guardadas, sin repartir otra vez. Si falta el
    precio de alguna línea de la proyección, o la proyección no tiene reparto,
    ventas_brutas queda vacío (no en 0) en todas sus filas, incluidas las del
    total (D-H6).
    """
    precios = {
        (fila.categoria_id, fila.producto_id): fila.precio
        for fila in presupuesto.precios.all()
    }
    filas = list(_filas_por_linea_guardadas(proyeccion))
    totales = {total.numero_periodo: total for total in _filas_totales(proyeccion)}
    por_periodo = {}
    for fila in filas:
        por_periodo.setdefault(fila.numero_periodo, []).append(fila)

    calculadas = bool(filas)
    if calculadas:
        try:
            for numero, lineas in por_periodo.items():
                montos, total = ventas_brutas(
                    [(fila.unidades, precios.get((fila.categoria_id, fila.producto_id))) for fila in lineas]
                )
                for fila, monto in zip(lineas, montos):
                    fila.ventas_brutas = monto
                totales[numero].ventas_brutas = total
        except PrecioFaltante:
            calculadas = False
    if not calculadas:
        # Sin reparto o sin algún precio: ningún monto, ni siquiera en los totales.
        for fila in filas + list(totales.values()):
            fila.ventas_brutas = None
    DetalleProyeccion.objects.bulk_update(filas + list(totales.values()), ["ventas_brutas"])


def _calcular_descuentos(presupuesto, proyeccion):
    """Paso 10 (HU-29, TI-29.2): descuentos y ventas netas de las filas guardadas.

    Usa las ventas brutas que acaba de guardar _calcular_ventas_brutas y el
    porcentaje de DescuentoLinea de cada línea y periodo (0 si no hay fila). La
    fila del total lleva la suma del periodo. Si las ventas brutas están vacías
    (falta un precio o no hay reparto), descuento y ventas_netas también quedan
    vacíos en todas las filas, incluidas las del total.
    """
    porcentajes = {
        (fila.categoria_id, fila.producto_id, fila.numero_periodo): fila.porcentaje
        for fila in presupuesto.descuentos.all()
    }
    filas = list(_filas_por_linea_guardadas(proyeccion))
    totales = {total.numero_periodo: total for total in _filas_totales(proyeccion)}
    por_periodo = {}
    for fila in filas:
        por_periodo.setdefault(fila.numero_periodo, []).append(fila)

    calculadas = bool(filas) and all(fila.ventas_brutas is not None for fila in filas)
    if calculadas:
        for numero, lineas in por_periodo.items():
            descuentos, netas, total_descuentos, total_netas = aplicar_descuentos(
                [
                    (
                        fila.ventas_brutas,
                        porcentajes.get((fila.categoria_id, fila.producto_id, numero), Decimal("0")),
                    )
                    for fila in lineas
                ]
            )
            for fila, descuento, neta in zip(lineas, descuentos, netas):
                fila.descuento = descuento
                fila.ventas_netas = neta
            totales[numero].descuento = total_descuentos
            totales[numero].ventas_netas = total_netas
    else:
        for fila in filas + list(totales.values()):
            fila.descuento = None
            fila.ventas_netas = None
    DetalleProyeccion.objects.bulk_update(
        filas + list(totales.values()), ["descuento", "ventas_netas"]
    )


def _calcular_contado_credito(presupuesto, proyeccion):
    """Paso 11 (HU-30, TI-30.1): contado y crédito de cada periodo de la proyección.

    Se calculan sobre las ventas netas del periodo que acaba de guardar
    _calcular_descuentos, solo en la fila del total: las filas por línea no los
    llevan. Si faltan las ventas netas o el porcentaje, los dos quedan vacíos
    (no en 0). Un 0 % es un dato y sí se calcula.
    """
    porcentaje = presupuesto.porcentaje_contado
    totales = list(_filas_totales(proyeccion))
    for total in totales:
        if total.ventas_netas is None or porcentaje is None:
            total.contado = total.credito = None
        else:
            total.contado, total.credito = contado_credito(total.ventas_netas, porcentaje)
    DetalleProyeccion.objects.bulk_update(totales, ["contado", "credito"])


def precios_faltantes(proyeccion):
    """Nombres de las líneas de la proyección que no tienen precio, en orden.

    Solo cuentan las líneas de las filas por línea guardadas: una línea creada
    después de proyectar no entra. Lista vacía si no hay reparto.
    """
    con_precio = set(proyeccion.presupuesto.precios.values_list("categoria_id", "producto_id"))
    nombres = []
    vistas = set()
    for fila in _filas_por_linea_guardadas(proyeccion):
        clave = (fila.categoria_id, fila.producto_id)
        if clave in vistas:
            continue
        vistas.add(clave)
        if clave not in con_precio:
            nombres.append(_nombre_linea(fila.categoria, fila.producto))
    return nombres


def obtener_distribucion(proyeccion):
    """Periodos de la proyección, cada uno con su total y sus líneas.

    Devuelve una lista de diccionarios con numero, etiqueta, total (la fila
    del total) y lineas (las filas por línea, en el orden de las categorías y
    los productos; vacía si no hay reparto).
    """
    lineas = {}
    filas = (
        proyeccion.detalles.filter(categoria__isnull=False)
        .select_related("categoria", "producto")
        .order_by("categoria__orden", "categoria_id", "producto__orden", "producto_id")
    )
    for fila in filas:
        lineas.setdefault(fila.numero_periodo, []).append(fila)
    return [
        {
            "numero": total.numero_periodo,
            "etiqueta": total.etiqueta,
            "total": total,
            "lineas": lineas.get(total.numero_periodo, []),
        }
        for total in _filas_totales(proyeccion)
    ]


def motivo_sin_reparto(proyeccion):
    """Por qué la proyección no tiene filas por línea; None si las tiene.

    El motivo no se guarda: se vuelve a intentar el reparto, sin guardarlo,
    con la participación actual.
    """
    if proyeccion.detalles.filter(categoria__isnull=False).exists():
        return None
    try:
        _filas_por_linea(proyeccion.presupuesto, proyeccion)
    except ParticipacionInvalida as error:
        return str(error)
    return "Esta proyección se guardó sin reparto; proyecta otra vez para verlo."


def resumen_presupuesto(proyeccion):
    """Resumen de una proyección guardada (HU-15, TI-15.2): lo usan la web y la API.

    Solo lee: los montos son los que guardó recalcular_presupuesto. Devuelve un
    diccionario con periodos (lo que devuelve obtener_distribucion), totales
    (unidades y los cinco montos), indicadores y cuadre (paso 13, en calculos).
    El total de un monto es la suma de los periodos ya redondeados, o None si
    falta en alguno.
    """
    periodos = obtener_distribucion(proyeccion)
    datos = [
        {
            "unidades": periodo["total"].unidades,
            "unidades_lineas": [linea.unidades for linea in periodo["lineas"]],
            **{campo: getattr(periodo["total"], campo) for campo in MONTOS_PERIODO},
        }
        for periodo in periodos
    ]

    totales = {"unidades": sum(dato["unidades"] for dato in datos)}
    for campo in MONTOS_PERIODO:
        montos = [dato[campo] for dato in datos]
        totales[campo] = None if None in montos else sum(montos, Decimal("0.00"))

    # Una categoría con productos suma los de todas sus líneas. Las líneas ya
    # vienen en el orden de las categorías, que es el que resuelve un empate.
    por_categoria = {}
    if totales["ventas_brutas"] is not None:
        for periodo in periodos:
            for linea in periodo["lineas"]:
                nombre = linea.categoria.nombre
                por_categoria[nombre] = por_categoria.get(nombre, 0) + linea.ventas_brutas

    return {
        "periodos": periodos,
        "totales": totales,
        "indicadores": indicadores(datos, list(por_categoria.items())),
        "cuadre": controles_cuadre(datos),
    }


def aviso_resumen(proyeccion, totales, falta_porcentaje):
    """Qué dato falta en el resumen: un solo aviso, el primero que hay que resolver.

    Lo usan la pantalla del resumen y la API (HU-19, TI-19.2); cada una pone su
    texto. totales son los de resumen_presupuesto. Devuelve (tipo, detalle), o
    (None, None) si no falta nada. Sin reparto no hay ventas brutas, y sin
    ellas no hay contado: por eso van en ese orden.
    """
    motivo = motivo_sin_reparto(proyeccion)
    if motivo:
        return "sin_reparto", motivo
    faltan = precios_faltantes(proyeccion)
    if faltan:
        return "sin_precio", ", ".join(faltan)
    if totales["ventas_netas"] is None or (totales["contado"] is None and not falta_porcentaje):
        return "sin_actualizar", None
    if falta_porcentaje:
        return "sin_porcentaje", None
    return None, None


# Empresas (HU-02, TI-02.1).


def crear_empresa(nombre, unidad_medida, tipo_periodo, usuario=None):
    """Crea la empresa (moneda USD) y su "Presupuesto principal" en una sola transaccion.

    Si la crea un CONTADOR, se le asigna sola (HU-01). Si algo falla, no se
    guarda ni la empresa ni el presupuesto ni la asignacion.
    """
    with transaction.atomic():
        empresa = Empresa.objects.create(
            nombre=nombre.strip(),
            unidad_medida=unidad_medida,
            moneda="USD",
            tipo_periodo=tipo_periodo,
        )
        # El nombre por defecto del modelo es "Presupuesto principal".
        Presupuesto.objects.create(empresa=empresa)
        if rol_usuario(usuario) == Rol.CONTADOR:
            asignar_empresa(usuario, empresa)
    return empresa


def empresa_tiene_datos(empresa):
    """Indica si algun presupuesto de la empresa tiene historial o proyecciones.

    Si los tiene, su tipo de periodo ya no se puede cambiar (HU-02, D-H2).
    """
    return (
        PeriodoHistorico.objects.filter(presupuesto__empresa=empresa).exists()
        or Proyeccion.objects.filter(presupuesto__empresa=empresa).exists()
    )


# Historial (HU-08, TI-08.3).


def obtener_historial(presupuesto):
    """Historial del presupuesto, listo para serie_total y calcular_recta.

    Devuelve un diccionario con:
    - numeros: los X de PeriodoHistorico, en orden.
    - etiquetas: el texto de cada periodo, en el mismo orden.
    - lineas: una lista de unidades por línea, en orden de periodo. Cada
      producto es una línea y una categoría sin productos también, en el
      orden de las categorías (mismo criterio que _lineas de HU-12).

    Una venta que falta cuenta como 0. Las ventas sin producto de una
    categoría que sí tiene productos no se cuentan. No suma nada: la serie Y
    la arma calculos.serie_total (regla 3.3).
    """
    periodos = list(presupuesto.periodos_historicos.order_by("numero"))
    unidades = {
        (fila["periodo_id"], fila["categoria_id"], fila["producto_id"]): fila["unidades"]
        for fila in VentaHistorica.objects.filter(periodo__presupuesto=presupuesto).values(
            "periodo_id", "categoria_id", "producto_id", "unidades"
        )
    }
    categorias = presupuesto.empresa.categorias.prefetch_related("productos")
    return _armar_historial(periodos, unidades, categorias)


def _armar_historial(periodos, unidades, categorias):
    """El diccionario de obtener_historial, con los datos ya leídos.

    unidades va por (periodo_id, categoria_id, producto_id) y puede traer también
    las de otras empresas: cada periodo solo toma las suyas.
    """
    claves = []
    for categoria in categorias:
        productos = list(categoria.productos.all())
        if productos:
            claves.extend((categoria.id, producto.id) for producto in productos)
        else:
            claves.append((categoria.id, None))

    return {
        "numeros": [periodo.numero for periodo in periodos],
        "etiquetas": [periodo.etiqueta for periodo in periodos],
        "lineas": [
            [unidades.get((periodo.id, categoria_id, producto_id), 0) for periodo in periodos]
            for categoria_id, producto_id in claves
        ],
    }


# Categorias y productos (HU-03, TI-03.1).

MENSAJE_PRIMER_PRODUCTO = (
    "No se puede agregar el primer producto a «{categoria}» porque ya tiene ventas "
    "históricas, precio o participación manual registrados como categoría."
)


def categoria_tiene_datos_como_linea(categoria):
    """Indica si la categoria tiene datos guardados como linea (con producto vacio).

    Cuenta ventas historicas, precios y participacion manual de cualquier
    presupuesto de la empresa (D-H5).
    """
    return bool(categorias_con_datos_como_linea([categoria]))


def categorias_con_datos_como_linea(categorias):
    """Los id de las categorias que tienen datos guardados como linea, en una sola consulta.

    Es la regla de categoria_tiene_datos_como_linea para varias a la vez (F-A19).
    """
    consultas = [
        modelo.objects.filter(categoria__in=categorias, producto__isnull=True)
        .order_by()
        .values_list("categoria_id", flat=True)
        for modelo in (VentaHistorica, PrecioLinea, ParticipacionManual)
    ]
    return set(consultas[0].union(*consultas[1:]))


def categorias_por_empresa(empresas):
    """Los nombres de las categorias de cada empresa, para elegir una (F-A19).

    Recibe empresas ya filtradas con empresas_visibles. Devuelve, en el mismo
    orden, diccionarios con empresa y categorias (los nombres, en su orden). Lee
    las de todas juntas: hace las mismas consultas con 3 empresas que con 200.
    """
    empresas = list(empresas)
    prefetch_related_objects(empresas, "categorias")
    return [
        {
            "empresa": empresa,
            "categorias": [categoria.nombre for categoria in empresa.categorias.all()],
        }
        for empresa in empresas
    ]


def _siguiente_orden(consulta):
    mayor = consulta.aggregate(mayor=Max("orden"))["mayor"]
    return (mayor or 0) + 1


def crear_categoria(empresa, nombre):
    """Crea la categoria al final de las de la empresa y la devuelve.

    Deja pendientes de recalcular las proyecciones de la empresa (HU-31).
    """
    with transaction.atomic():
        categoria = Categoria.objects.create(
            empresa=empresa,
            nombre=nombre.strip(),
            orden=_siguiente_orden(empresa.categorias.all()),
        )
        _marcar_pendiente(empresa.presupuestos.all())
    return categoria


def crear_producto(categoria, nombre):
    """Crea el producto al final de los de la categoria y lo devuelve.

    Si es el primer producto y la categoria ya tiene datos como linea, lanza
    ValidationError con MENSAJE_PRIMER_PRODUCTO y no guarda nada (D-H5). Deja
    pendientes de recalcular las proyecciones de la empresa (HU-31).
    """
    with transaction.atomic():
        productos = categoria.productos.all()
        if not productos.exists() and categoria_tiene_datos_como_linea(categoria):
            raise ValidationError(MENSAJE_PRIMER_PRODUCTO.format(categoria=categoria.nombre))
        producto = Producto.objects.create(
            categoria=categoria,
            nombre=nombre.strip(),
            orden=_siguiente_orden(productos),
        )
        _marcar_pendiente(categoria.empresa.presupuestos.all())
    return producto


# Precios (HU-05, TI-05.1).

DOS_DECIMALES = Decimal("0.01")


def _lineas_con_precio(presupuesto):
    """Lineas de la empresa en su orden, con el precio guardado en el presupuesto.

    Devuelve una lista de diccionarios con categoria, producto (None si la linea
    es la categoria), nombre y precio (Decimal, o None si no tiene). Una
    categoria con productos no es linea: lo son sus productos.
    """
    precios = {
        (fila.categoria_id, fila.producto_id): fila.precio
        for fila in presupuesto.precios.all()
    }
    lineas = []
    for categoria in presupuesto.empresa.categorias.prefetch_related("productos"):
        productos = list(categoria.productos.all()) or [None]
        for producto in productos:
            clave = (categoria.id, producto.id if producto else None)
            lineas.append(
                {
                    "categoria": categoria,
                    "producto": producto,
                    "nombre": _nombre_linea(categoria, producto),
                    "precio": precios.get(clave),
                }
            )
    return lineas


def obtener_precios(presupuesto):
    """Todas las lineas de la empresa con su precio (o None), en orden."""
    return _lineas_con_precio(presupuesto)


def precios_por_empresa(empresas):
    """Cuántas líneas tiene cada empresa y cuántas ya tienen precio, para elegir una (F-A19).

    Recibe empresas ya filtradas con empresas_visibles. Devuelve, en el mismo
    orden, diccionarios con empresa, lineas y con_precio, del "Presupuesto
    principal". Hace las mismas consultas con 3 empresas que con 200.
    """
    empresas = list(empresas)
    prefetch_related_objects(empresas, "categorias__productos")
    con_precio = set(
        PrecioLinea.objects.filter(
            presupuesto__empresa__in=empresas, presupuesto__nombre=PRESUPUESTO_PRINCIPAL
        ).values_list("categoria_id", "producto_id")
    )
    filas = []
    for empresa in empresas:
        # Las mismas líneas de _lineas_con_precio, con lo que ya se leyó.
        claves = [
            (categoria.pk, producto and producto.pk)
            for categoria in empresa.categorias.all()
            for producto in list(categoria.productos.all()) or [None]
        ]
        filas.append(
            {
                "empresa": empresa,
                "lineas": len(claves),
                "con_precio": sum(clave in con_precio for clave in claves),
            }
        )
    return filas


def lineas_sin_precio(presupuesto):
    """Lineas que todavia no tienen precio, en orden.

    HU-14 la usa para no calcular las ventas brutas si la lista no esta vacia (D-H6).
    """
    return [linea for linea in _lineas_con_precio(presupuesto) if linea["precio"] is None]


def guardar_precios(presupuesto, precios):
    """Guarda los precios de las lineas del presupuesto.

    precios va de (categoria_id, producto_id o None) al precio (Decimal) o a
    None para dejar la linea sin precio (borra el que tenia). Primero valida
    todo: si una clave no es linea de la empresa, o un precio no es mayor que 0
    o tiene mas de 2 decimales, lanza ValidationError y no cambia nada. Si un
    monto no entra en la base, lanza CifrasDemasiadoGrandes y tampoco cambia
    nada (F-H5).
    """
    lineas = {
        (linea["categoria"].id, linea["producto"].id if linea["producto"] else None): linea
        for linea in _lineas_con_precio(presupuesto)
    }
    for clave, valor in precios.items():
        if clave not in lineas:
            raise ValidationError("Hay precios de líneas que no son de esta empresa.")
        if valor is None:
            continue
        valor = Decimal(valor)
        nombre = lineas[clave]["nombre"]
        if valor <= 0:
            raise ValidationError(f"El precio de «{nombre}» debe ser mayor que 0.")
        if valor != valor.quantize(DOS_DECIMALES):
            raise ValidationError(
                f"El precio de «{nombre}» admite como máximo 2 decimales."
            )

    with _avisar_cifras_grandes(), transaction.atomic():
        for (categoria_id, producto_id), valor in precios.items():
            filtro = {
                "presupuesto": presupuesto,
                "categoria_id": categoria_id,
                "producto_id": producto_id,
            }
            if valor is None:
                PrecioLinea.objects.filter(**filtro).delete()
            else:
                PrecioLinea.objects.update_or_create(**filtro, defaults={"precio": Decimal(valor)})
        # HU-14 (TI-14.2): los montos se recalculan solos al guardar un precio.
        recalcular_presupuesto(presupuesto)


# Descuentos por línea y periodo (HU-29, TI-29.2).


def obtener_descuentos(presupuesto):
    """Descuentos guardados: (categoria_id, producto_id o None, numero_periodo) -> porcentaje."""
    return {
        (fila.categoria_id, fila.producto_id, fila.numero_periodo): fila.porcentaje
        for fila in presupuesto.descuentos.all()
    }


def guardar_descuentos(presupuesto, descuentos):
    """Guarda los descuentos por línea y periodo y recalcula los montos.

    descuentos va de (categoria_id, producto_id o None, numero_periodo) al
    porcentaje (Decimal de 0 a 100) o a None. Un 0 o None borra la fila: sin
    fila el descuento es 0 %. Primero valida todo: si una línea no es de la
    empresa, el periodo es menor que 1 o el porcentaje está fuera de 0 a 100 o
    tiene más de 2 decimales, lanza ValidationError y no cambia nada. Funciona
    aunque no haya proyección vigente.
    """
    lineas = {
        (linea["categoria"].id, linea["producto"].id if linea["producto"] else None)
        for linea in lineas_venta(presupuesto.empresa)
    }
    limpios = {}
    for (categoria_id, producto_id, numero), valor in descuentos.items():
        if (categoria_id, producto_id) not in lineas:
            raise ValidationError("Hay descuentos de líneas que no son de esta empresa.")
        if numero < 1:
            raise ValidationError("El periodo del descuento debe ser 1 o mayor.")
        if valor is not None:
            valor = Decimal(valor)
            if not 0 <= valor <= 100:
                raise ValidationError("El descuento debe estar entre 0 % y 100 %.")
            if valor != valor.quantize(DOS_DECIMALES):
                raise ValidationError("El descuento admite como máximo 2 decimales.")
        limpios[(categoria_id, producto_id, numero)] = valor

    with transaction.atomic():
        for (categoria_id, producto_id, numero), valor in limpios.items():
            filtro = {
                "presupuesto": presupuesto,
                "categoria_id": categoria_id,
                "producto_id": producto_id,
                "numero_periodo": numero,
            }
            if not valor:
                DescuentoLinea.objects.filter(**filtro).delete()
            else:
                DescuentoLinea.objects.update_or_create(**filtro, defaults={"porcentaje": valor})
        recalcular_presupuesto(presupuesto)


# Contado y crédito (HU-30, TI-30.1).


def guardar_porcentaje_contado(presupuesto, porcentaje):
    """Guarda qué parte de las ventas netas se cobra al contado y recalcula.

    porcentaje va de 0 a 100, con 2 decimales como máximo. None deja la empresa
    sin porcentaje; un 0 es un dato y se guarda como 0. Si el valor no es
    válido, lanza ValidationError y no cambia nada. Las unidades proyectadas y
    su reparto no cambian.
    """
    if porcentaje is not None:
        porcentaje = Decimal(porcentaje)
        if not 0 <= porcentaje <= 100:
            raise ValidationError("El porcentaje debe estar entre 0 y 100.")
        if porcentaje != porcentaje.quantize(DOS_DECIMALES):
            raise ValidationError("El porcentaje admite como máximo 2 decimales.")

    with transaction.atomic():
        presupuesto.porcentaje_contado = porcentaje
        presupuesto.save(update_fields=["porcentaje_contado", "actualizado_en"])
        recalcular_presupuesto(presupuesto)


# Disponibilidad (HU-28, TI-28.1).


def obtener_disponibilidad(presupuesto):
    """Disponibilidad registrada: numero_periodo -> unidades. Un periodo sin dato no aparece."""
    return dict(presupuesto.disponibilidades.values_list("numero_periodo", "unidades"))


def guardar_disponibilidad(presupuesto, disponibilidad):
    """Guarda cuántas unidades puede ofrecer la empresa y actualiza lo que falta.

    disponibilidad va de numero_periodo a unidades (entero >= 0) o a None. None
    borra el dato; un 0 se guarda. Los periodos que no vienen no cambian. Si
    alguno no es válido, lanza ValidationError y no guarda ninguno. Funciona
    aunque no haya proyección vigente. No cambia las unidades proyectadas ni
    los montos.
    """
    for numero, unidades in disponibilidad.items():
        fila = Disponibilidad(numero_periodo=numero, unidades=0 if unidades is None else unidades)
        try:
            # type() y no isinstance: True cuenta como entero en Python.
            if type(fila.numero_periodo) is not int or type(fila.unidades) is not int:
                raise ValidationError("No es un entero.")
            fila.clean_fields(exclude=["presupuesto"])
        except ValidationError as error:
            raise ValidationError(
                "La disponibilidad de cada periodo debe ser un número entero mayor o igual a 0."
            ) from error

    with transaction.atomic():
        for numero, unidades in disponibilidad.items():
            if unidades is None:
                presupuesto.disponibilidades.filter(numero_periodo=numero).delete()
            else:
                presupuesto.disponibilidades.update_or_create(
                    numero_periodo=numero, defaults={"unidades": unidades}
                )
        vigente = proyeccion_vigente(presupuesto)
        if vigente is not None:
            _actualizar_faltante(presupuesto, vigente)


def _actualizar_faltante(presupuesto, proyeccion):
    """Compara el total de cada periodo con la disponibilidad y guarda lo que falta (paso 12).

    Va aparte de recalcular_presupuesto: no depende del reparto ni de los precios.
    """
    registrada = obtener_disponibilidad(presupuesto)
    totales = list(_filas_totales(proyeccion))
    for total in totales:
        total.faltante_disponibilidad = comparar_disponibilidad(
            total.unidades, registrada.get(total.numero_periodo)
        )
    DetalleProyeccion.objects.bulk_update(totales, ["faltante_disponibilidad"])


# Historial de ventas (HU-04, TI-04.2).


def aviso_historial(presupuesto):
    """Aviso para la pantalla del historial, o None si ya se puede calcular la recta.

    Con menos de MINIMO_PERIODOS el historial se guarda igual y solo se avisa
    cuántos periodos faltan (respuesta provisional a D-R2); el cálculo lo
    bloquea HU-08. Con 5 o más, los periodos deben ser 1, 2, ... n: si no lo
    son (solo puede pasar con datos cargados desde el admin), se devuelve el
    motivo de validar_historial, que es la única validación de periodos
    (acuerdo de HU-08).
    """
    numeros = list(
        presupuesto.periodos_historicos.order_by("numero").values_list("numero", flat=True)
    )
    faltan = MINIMO_PERIODOS - len(numeros)
    if faltan > 0:
        if faltan == 1:
            cuantos = "Falta 1 periodo"
        else:
            cuantos = f"Faltan {faltan} periodos"
        return (
            f"{cuantos} para poder calcular la recta "
            f"(se necesitan al menos {MINIMO_PERIODOS})."
        )
    try:
        validar_historial(numeros)
    except HistorialInvalido as error:
        return str(error)
    return None


# Historial de ventas (HU-04, TI-04.1).


def lineas_venta(empresa):
    """Lineas de venta de la empresa en su orden: cada producto, o la categoria si no tiene.

    Devuelve una lista de diccionarios con categoria, producto (None si la linea
    es la categoria) y nombre. Es la misma regla de lineas que en precios.
    """
    lineas = []
    for categoria in empresa.categorias.prefetch_related("productos"):
        productos = list(categoria.productos.all()) or [None]
        for producto in productos:
            lineas.append(
                {
                    "categoria": categoria,
                    "producto": producto,
                    "nombre": _nombre_linea(categoria, producto),
                }
            )
    return lineas


def _comprobar_lineas(presupuesto, unidades):
    """Lanza ValidationError si unidades no trae exactamente las lineas de la empresa."""
    esperadas = {
        (linea["categoria"].id, linea["producto"].id if linea["producto"] else None)
        for linea in lineas_venta(presupuesto.empresa)
    }
    recibidas = set(unidades)
    if recibidas != esperadas:
        raise ValidationError(
            "Las categorías o productos de la empresa cambiaron. "
            "Vuelve a abrir el formulario e ingresa las unidades otra vez."
        )


def agregar_periodo(presupuesto, etiqueta, unidades):
    """Registra un periodo al final del historial (X = n + 1) con sus unidades por linea.

    unidades es {(categoria_id, producto_id o None): unidades}, como lo devuelve
    PeriodoHistoricoForm.unidades(). Devuelve el periodo creado. Deja la
    proyección pendiente de recalcular (HU-31).
    """
    _comprobar_lineas(presupuesto, unidades)
    with transaction.atomic():
        mayor = presupuesto.periodos_historicos.aggregate(mayor=Max("numero"))["mayor"] or 0
        periodo = PeriodoHistorico.objects.create(
            presupuesto=presupuesto, numero=mayor + 1, etiqueta=etiqueta
        )
        VentaHistorica.objects.bulk_create(
            VentaHistorica(
                periodo=periodo, categoria_id=categoria_id, producto_id=producto_id, unidades=valor
            )
            for (categoria_id, producto_id), valor in unidades.items()
        )
        _marcar_pendiente(Presupuesto.objects.filter(pk=presupuesto.pk))
    return periodo


def editar_periodo(periodo, etiqueta, unidades):
    """Cambia la etiqueta y las unidades de un periodo; crea la fila de una linea nueva.

    Deja la proyección pendiente de recalcular (HU-31) solo si cambia alguna
    unidad: la etiqueta no entra en el cálculo, y una linea sin fila ya cuenta como 0.
    """
    _comprobar_lineas(periodo.presupuesto, unidades)
    with transaction.atomic():
        guardadas = unidades_de_periodo(periodo)
        cambian = any(guardadas.get(clave, 0) != valor for clave, valor in unidades.items())
        periodo.etiqueta = etiqueta
        periodo.save(update_fields=["etiqueta"])
        for (categoria_id, producto_id), valor in unidades.items():
            VentaHistorica.objects.update_or_create(
                periodo=periodo,
                categoria_id=categoria_id,
                producto_id=producto_id,
                defaults={"unidades": valor},
            )
        if cambian:
            _marcar_pendiente(Presupuesto.objects.filter(pk=periodo.presupuesto_id))


def eliminar_ultimo_periodo(presupuesto):
    """Elimina el periodo de mayor numero (D-R1) y devuelve ese numero.

    Sus ventas se borran en cascada. Así los periodos siguen siendo 1, 2, ... n.
    Deja la proyección pendiente de recalcular (HU-31).
    """
    ultimo = presupuesto.periodos_historicos.order_by("-numero").first()
    if ultimo is None:
        raise ValidationError("No hay periodos para eliminar.")
    numero = ultimo.numero
    with transaction.atomic():
        ultimo.delete()
        _marcar_pendiente(Presupuesto.objects.filter(pk=presupuesto.pk))
    return numero


def unidades_de_periodo(periodo):
    """Unidades guardadas del periodo: {(categoria_id, producto_id o None): unidades}."""
    return {
        (venta.categoria_id, venta.producto_id): venta.unidades for venta in periodo.ventas.all()
    }


def periodos_con_ventas(presupuesto, lineas):
    """Filas de la tabla del historial: cada periodo con sus unidades en el orden de lineas.

    Una linea sin fila guardada queda en None (la pantalla muestra "—"), a
    diferencia de obtener_historial, que la cuenta como 0 para el cálculo.
    """
    claves = [
        (linea["categoria"].id, linea["producto"].id if linea["producto"] else None)
        for linea in lineas
    ]
    filas = []
    for periodo in presupuesto.periodos_historicos.order_by("numero").prefetch_related("ventas"):
        guardadas = unidades_de_periodo(periodo)
        filas.append({"periodo": periodo, "valores": [guardadas.get(clave) for clave in claves]})
    return filas


def resumen_historial(filas):
    """Totales del historial y su mejor periodo, para la pantalla (F-A19).

    filas es lo que devuelve periodos_con_ventas: a cada una le agrega total, la
    suma de lo registrado, o None si no tiene ningún dato. Devuelve total (de
    todo el historial, o None) y mejor (la fila de más ventas; si dos empatan,
    la más reciente; None si nada se vendió). No hace consultas.
    """
    mejor = None
    for fila in filas:
        registrados = [valor for valor in fila["valores"] if valor is not None]
        fila["total"] = sum(registrados) if registrados else None
        if fila["total"] and (mejor is None or fila["total"] >= mejor["total"]):
            mejor = fila
    totales = [fila["total"] for fila in filas if fila["total"] is not None]
    return {"total": sum(totales) if totales else None, "mejor": mejor}


def periodo_anterior(presupuesto, numero):
    """El periodo que va antes de numero: su etiqueta y sus unidades, o None si no hay (F-A19)."""
    periodo = (
        presupuesto.periodos_historicos.filter(numero__lt=numero).order_by("-numero").first()
    )
    if periodo is None:
        return None
    return {"etiqueta": periodo.etiqueta, "unidades": unidades_de_periodo(periodo)}


def sugerir_etiqueta(presupuesto):
    """El nombre que sigue a los del historial, o "" si no siguen un orden (F-A19).

    Lo da etiquetas_siguientes, de calculos. Cuando no reconoce los nombres
    devuelve "Periodo" y el número que recibe: por eso se le pregunta con dos
    números distintos, y si la respuesta cambia es que solo era ese relleno.
    """
    etiquetas = list(
        presupuesto.periodos_historicos.order_by("numero").values_list("etiqueta", flat=True)
    )
    cantidad = len(etiquetas)
    [sugerida], [otra] = (etiquetas_siguientes(etiquetas, n, 1) for n in (cantidad, cantidad + 1))
    return sugerida if sugerida == otra else ""


# Usuarios, roles y empresas visibles (HU-01, TI-01.4). Los usan la web y la API.


def _perfil(usuario):
    if not getattr(usuario, "is_authenticated", False):
        return None
    try:
        return usuario.perfil
    except ObjectDoesNotExist:
        return None


def rol_usuario(usuario):
    """Rol del usuario según su perfil. Un superusuario sin perfil es SUPERADMIN.

    Devuelve None si no tiene sesión, o si no tiene perfil y no es superusuario:
    así un usuario creado a mano sin perfil no ve ninguna empresa.
    """
    perfil = _perfil(usuario)
    if perfil is not None:
        return Rol(perfil.rol)
    if getattr(usuario, "is_authenticated", False) and usuario.is_superuser:
        return Rol.SUPERADMIN
    return None


def empresas_visibles(usuario):
    """QuerySet de las empresas que el usuario puede ver.

    SUPERADMIN: todas. Contador y gerente: solo las asignadas. Ninguna si el
    usuario no está activo o no tiene rol. Siempre es un QuerySet, para poder
    usarlo con get_object_or_404.
    """
    rol = rol_usuario(usuario)
    if rol is None or not usuario.is_active:
        return Empresa.objects.none()
    if rol == Rol.SUPERADMIN:
        return Empresa.objects.all()
    return Empresa.objects.filter(usuarios_asignados__usuario=usuario)


def tiene_clave_temporal(usuario):
    """True si otra persona le puso la contraseña y todavía no la cambia."""
    perfil = _perfil(usuario)
    return perfil is not None and perfil.debe_cambiar_clave


def buscar_usuario(nombre):
    """Usuario con ese nombre, sin distinguir mayusculas ni espacios al inicio o al final.

    "Pedro" y "pedro" son el mismo (HU-01). Devuelve None si no existe.
    """
    nombre = (nombre or "").strip()
    if not nombre:
        return None
    return get_user_model().objects.filter(username__iexact=nombre).first()


def asignar_empresa(usuario, empresa):
    """Asigna la empresa al usuario; si ya la tenia, no la duplica."""
    asignacion, _ = UsuarioEmpresa.objects.get_or_create(usuario=usuario, empresa=empresa)
    return asignacion


def quitar_empresa(usuario, empresa):
    """Le quita al usuario el acceso a la empresa; si no lo tenía, no hace nada."""
    UsuarioEmpresa.objects.filter(usuario=usuario, empresa=empresa).delete()


MENSAJE_NO_ES_GERENTE = "Ese usuario ya existe y no es un gerente activo; no se puede agregar."
MENSAJE_FALTA_CLAVE = "Escribe una contraseña para el gerente nuevo."


def agregar_gerente(nombre, clave, empresa):
    """El contador agrega un gerente a una empresa suya (HU-01, TI-01.6).

    Si el gerente ya existe (sin distinguir mayúsculas), solo se le asigna la
    empresa: no se cambia su contraseña ni sus otras empresas. Si el usuario
    existe pero no es un gerente activo, se rechaza sin cambiar nada (D-H7).
    Si no existe, se crea con rol GERENTE y la contraseña queda temporal,
    porque la puso otra persona. Devuelve (usuario, creado).
    """
    existente = buscar_usuario(nombre)
    if existente is not None:
        if not existente.is_active or rol_usuario(existente) != Rol.GERENTE:
            raise ValidationError(MENSAJE_NO_ES_GERENTE)
        asignar_empresa(existente, empresa)
        return existente, False
    if not clave:
        raise ValidationError(MENSAJE_FALTA_CLAVE)
    with transaction.atomic():
        usuario = get_user_model().objects.create_user(username=nombre.strip(), password=clave)
        PerfilUsuario.objects.create(usuario=usuario, rol=Rol.GERENTE, debe_cambiar_clave=True)
        asignar_empresa(usuario, empresa)
    return usuario, True


# F-A16 (TI-00.6): crear un gerente y editar sus empresas. El contador solo ve y
# cambia las suyas; las que el gerente tiene de otro contador no se tocan (CP-25).

MENSAJE_EMPRESA_AJENA = "Elige solo entre tus empresas. No se guardó ningún cambio."
MENSAJE_FALTA_EMPRESA = "Marca al menos una empresa."
MENSAJE_GERENTE_DESACTIVADO = "El gerente está desactivado: puedes quitarle empresas, pero no darle nuevas."
MENSAJE_GERENTE_AJENO = "Ese gerente ya no ve ninguna de tus empresas."


# Letras y números, sin los que se confunden al copiarlos a mano.
CARACTERES_CLAVE = "".join(c for c in string.ascii_letters + string.digits if c not in "0O1lI")
LARGO_CLAVE = 12


def generar_clave_temporal():
    """Contraseña al azar para sugerir al crear un gerente. No se guarda en ningún lado."""
    while True:
        clave = "".join(secrets.choice(CARACTERES_CLAVE) for _ in range(LARGO_CLAVE))
        if clave.isalpha() or clave.isdigit():
            continue  # Debe llevar letras y números.
        try:
            validate_password(clave)
        except ValidationError:
            continue
        return clave


class GerenteExistente(Exception):
    """El usuario ya es un gerente activo y falta confirmar que se le da acceso."""


def es_gerente_activo(usuario):
    return usuario.is_active and rol_usuario(usuario) == Rol.GERENTE


def gerentes_visibles(usuario):
    """QuerySet de los gerentes que ven al menos una empresa del usuario, también los desactivados."""
    asignaciones = UsuarioEmpresa.objects.filter(empresa__in=empresas_visibles(usuario))
    return get_user_model().objects.filter(
        perfil__rol=Rol.GERENTE, pk__in=asignaciones.values("usuario")
    )


def _empresas_propias(contador, empresas):
    """Las empresas recibidas, comprobando que todas sean visibles para el contador."""
    pedidas = {empresa.pk for empresa in empresas}
    propias = list(empresas_visibles(contador).filter(pk__in=pedidas))
    if len(propias) != len(pedidas):
        raise ValidationError(MENSAJE_EMPRESA_AJENA)
    return propias


def guardar_empresas_gerente(contador, gerente, empresas):
    """Deja al gerente con esas empresas del contador, todo o nada.

    Solo compara dentro de las empresas del contador, así que las demás del
    gerente quedan como estaban. A un gerente desactivado se le puede quitar
    acceso, pero no darle empresas nuevas (D-H7).
    """
    with transaction.atomic():
        # Se bloquea la fila del gerente por si se guarda dos veces a la vez.
        gerente = (
            gerentes_visibles(contador).select_for_update(of=("self",)).filter(pk=gerente.pk).first()
        )
        if gerente is None:
            raise ValidationError(MENSAJE_GERENTE_AJENO)
        marcadas = set(_empresas_propias(contador, empresas))
        actuales = set(
            empresas_visibles(contador).filter(
                pk__in=UsuarioEmpresa.objects.filter(usuario=gerente).values("empresa")
            )
        )
        nuevas = marcadas - actuales
        if nuevas and not gerente.is_active:
            raise ValidationError(MENSAJE_GERENTE_DESACTIVADO)
        for empresa in nuevas:
            asignar_empresa(gerente, empresa)
        for empresa in actuales - marcadas:
            quitar_empresa(gerente, empresa)


def crear_gerente(contador, nombre, clave, empresas, confirmado=False):
    """Crea un gerente con una o varias empresas del contador, todo o nada.

    Si el usuario ya es un gerente activo, lanza GerenteExistente y no guarda
    nada. Con confirmado=True le agrega las empresas, sin quitarle otras ni
    cambiar su contraseña. Los demás casos son los de agregar_gerente (D-H7).
    Devuelve (usuario, creado).
    """
    propias = _empresas_propias(contador, empresas)
    if not propias:
        raise ValidationError(MENSAJE_FALTA_EMPRESA)
    with transaction.atomic():
        gerente, creado = agregar_gerente(nombre, clave, propias[0])
        if not creado and not confirmado:
            # Dentro de la transacción: deshace la empresa que se acaba de asignar.
            raise GerenteExistente
        for empresa in propias[1:]:
            asignar_empresa(gerente, empresa)
    return gerente, creado


MENSAJE_FALTA_SUPERADMIN = "Faltan el usuario o la contraseña del superadministrador inicial."
MENSAJE_SUPERADMIN_OCUPADO = "Ese nombre ya es de otro usuario; elige otro para el superadministrador inicial."


def crear_superadmin_inicial(nombre, clave):
    """Crea el primer superadministrador, con su perfil (IT-02, TI-02.4).

    Si ya hay uno, aunque tenga otro nombre, no hace nada y devuelve None: se
    llama en cada publicación y no debe cambiar su contraseña. Lanza
    ValidationError si falta un dato, si el nombre ya es de otro usuario o si la
    contraseña no cumple las reglas. Ningún mensaje incluye la contraseña.
    """
    modelo = get_user_model()
    if modelo.objects.filter(is_superuser=True).exists():
        return None
    nombre = (nombre or "").strip()
    if not nombre or not clave:
        raise ValidationError(MENSAJE_FALTA_SUPERADMIN)
    if buscar_usuario(nombre) is not None:
        raise ValidationError(MENSAJE_SUPERADMIN_OCUPADO)
    validate_password(clave, modelo(username=nombre))
    with transaction.atomic():
        usuario = modelo.objects.create_superuser(username=nombre, password=clave)
        # Eligió su contraseña, así que no es temporal.
        PerfilUsuario.objects.create(usuario=usuario, rol=Rol.SUPERADMIN)
    return usuario


def marcar_clave_temporal(usuario, temporal):
    """Activa o apaga la marca de contraseña temporal del perfil del usuario."""
    PerfilUsuario.objects.filter(usuario=usuario).update(debe_cambiar_clave=temporal)


MENSAJE_CLAVE_REPETIDA = "La contraseña nueva no puede ser igual a la temporal."


def validar_clave_nueva(usuario, actual, nueva):
    """Reglas de una contraseña nueva, las mismas en la web y en la API (HU-35, TI-35.1).

    Son las de Django y, mientras la contraseña sea temporal, no repetirla,
    porque la conoce quien creó la cuenta. Si no las cumple, lanza
    ValidationError con todos los motivos. actual es la contraseña de hoy, que
    quien llama ya comprobó: por eso basta comparar los dos textos.
    """
    motivos = []
    if nueva == actual and tiene_clave_temporal(usuario):
        motivos.append(MENSAJE_CLAVE_REPETIDA)
    try:
        validate_password(nueva, usuario)
    except ValidationError as error:
        motivos.extend(error.messages)
    if motivos:
        raise ValidationError(motivos)


def cambiar_clave_temporal(usuario, actual, nueva):
    """Valida la contraseña nueva y la guarda en lugar de la temporal (HU-35, TI-35.1).

    La contraseña y la marca cambian juntas: si algo falla, no cambia ninguna.
    """
    validar_clave_nueva(usuario, actual, nueva)
    with transaction.atomic():
        usuario.set_password(nueva)
        usuario.save(update_fields=["password"])
        marcar_clave_temporal(usuario, False)


# Lo que la web y la API comparten para mostrar la proyección (HU-19, TI-19.1).

PRESUPUESTO_PRINCIPAL = Presupuesto._meta.get_field("nombre").default


def presupuesto_principal(empresa):
    """El "Presupuesto principal" de la empresa, o None si no lo tiene."""
    return empresa.presupuestos.filter(nombre=PRESUPUESTO_PRINCIPAL).first()


# Inicio y tarjetas de "Empresas" (F-A15, TI-00.6).


def numeros_panel(usuario):
    """Los números de Inicio para el contador y el superadministrador.

    Devuelve un diccionario con empresas, con_proyeccion, sin_proyeccion,
    gerentes y contadores. Las empresas son las de empresas_visibles. El
    superadministrador cuenta los usuarios activos de cada rol; el contador, los
    gerentes de su lista, sin repetir, y contadores queda en None.
    """
    visibles = empresas_visibles(usuario)
    vigentes = Proyeccion.objects.filter(
        presupuesto__empresa=OuterRef("pk"),
        presupuesto__nombre=PRESUPUESTO_PRINCIPAL,
        vigente=True,
    )
    empresas = visibles.count()
    con_proyeccion = visibles.filter(Exists(vigentes)).count()
    contadores = None
    if rol_usuario(usuario) == Rol.SUPERADMIN:
        activos = PerfilUsuario.objects.filter(usuario__is_active=True)
        contadores = activos.filter(rol=Rol.CONTADOR).count()
        gerentes = activos.filter(rol=Rol.GERENTE).count()
    else:
        gerentes = (
            UsuarioEmpresa.objects.filter(
                empresa__in=visibles, usuario__perfil__rol=Rol.GERENTE
            )
            .values("usuario")
            .distinct()
            .count()
        )
    return {
        "empresas": empresas,
        "con_proyeccion": con_proyeccion,
        "sin_proyeccion": empresas - con_proyeccion,
        "gerentes": gerentes,
        "contadores": contadores,
    }


def _agrupar(filas, campo):
    """{valor del campo: [filas]}, en el orden en que llegan."""
    grupos = {}
    for fila in filas:
        grupos.setdefault(getattr(fila, campo), []).append(fila)
    return grupos


def _leer_historiales(empresas):
    """El presupuesto principal y el historial de cada empresa: {id: (presupuesto o None, historial)}.

    empresas es una lista. Lee los datos de todas juntas: hace las mismas
    consultas con 3 que con 200. Cada historial es como el de obtener_historial,
    con vendido: el total de cada periodo.
    """
    prefetch_related_objects(empresas, "categorias__productos")
    presupuestos = {
        presupuesto.empresa_id: presupuesto
        for presupuesto in Presupuesto.objects.filter(
            empresa__in=empresas, nombre=PRESUPUESTO_PRINCIPAL
        )
    }
    ids = [presupuesto.pk for presupuesto in presupuestos.values()]
    periodos = _agrupar(
        PeriodoHistorico.objects.filter(presupuesto__in=ids).order_by("numero"),
        "presupuesto_id",
    )
    unidades = {
        (periodo, categoria, producto): cantidad
        for periodo, categoria, producto, cantidad in VentaHistorica.objects.filter(
            periodo__presupuesto__in=ids
        )
        .order_by()
        .values_list("periodo_id", "categoria_id", "producto_id", "unidades")
    }
    historiales = {}
    for empresa in empresas:
        presupuesto = presupuestos.get(empresa.pk)
        historial = _armar_historial(
            periodos.get(presupuesto.pk, []) if presupuesto else [],
            unidades,
            empresa.categorias.all(),
        )
        # Sin categorías no hay líneas que sumar: cada periodo vale 0.
        historial["vendido"] = serie_total(historial["lineas"]) or [0] * len(historial["numeros"])
        historiales[empresa.pk] = (presupuesto, historial)
    return historiales


def historial_por_empresa(empresas):
    """Lo vendido en cada periodo por cada empresa, para elegir una (F-A19).

    Recibe empresas ya filtradas con empresas_visibles. Devuelve, en el mismo
    orden, diccionarios con empresa y vendido (vacío sin historial).
    """
    empresas = list(empresas)
    historiales = _leer_historiales(empresas)
    return [
        {"empresa": empresa, "vendido": historiales[empresa.pk][1]["vendido"]}
        for empresa in empresas
    ]


def tarjetas_empresas(empresas):
    """Lo que muestra la tarjeta de cada empresa, en el orden recibido.

    Recibe empresas ya filtradas con empresas_visibles. Devuelve una lista de
    diccionarios con empresa, con_proyeccion, barras y ultimo (las unidades del
    último periodo vendido, o None sin historial). Cada barra lleva unidades y
    proyectado; unidades es None en un periodo eliminado después de proyectar.
    Sin historial no hay barras.

    Lee los datos de todas las empresas juntos: hace las mismas consultas con 3
    que con 200. Las filas se arman igual que en obtener_historial y obtener_grafico.
    """
    empresas = list(empresas)
    historiales = _leer_historiales(empresas)
    ids = [presupuesto.pk for presupuesto, _ in historiales.values() if presupuesto]
    # La última de cada presupuesto es la que da proyeccion_vigente.
    vigentes = {
        proyeccion.presupuesto_id: proyeccion
        for proyeccion in Proyeccion.objects.filter(
            presupuesto__in=ids, vigente=True
        ).order_by("fecha_calculo", "id")
    }
    totales = _agrupar(
        DetalleProyeccion.objects.filter(
            proyeccion__in=[proyeccion.pk for proyeccion in vigentes.values()],
            categoria__isnull=True,
        ).order_by("numero_periodo"),
        "proyeccion_id",
    )

    tarjetas = []
    for empresa in empresas:
        presupuesto, historial = historiales[empresa.pk]
        vigente = vigentes.get(presupuesto.pk) if presupuesto else None
        vendido = historial["vendido"]
        if not vendido:
            barras = []
        elif vigente is None:
            barras = [{"unidades": valor, "proyectado": False} for valor in vendido]
        else:
            barras = [
                {
                    "unidades": fila["real"] if fila["proyectado"] is None else fila["proyectado"],
                    "proyectado": fila["proyectado"] is not None,
                }
                for fila in _armar_grafico(vigente, historial, totales.get(vigente.pk, []))
            ]
        tarjetas.append(
            {
                "empresa": empresa,
                "con_proyeccion": vigente is not None,
                "barras": barras,
                "ultimo": vendido[-1] if vendido else None,
            }
        )
    return tarjetas


def cuatro_decimales(valor):
    """Solo presentación: 4 decimales, redondeo aritmético y coma decimal."""
    return str(_redondear(Decimal(valor), CUATRO_DECIMALES)).replace(".", ",")


def texto_r2(r2):
    """R² con 4 decimales, a partir de los 6 que se guardan (HU-11).

    Así la pantalla que lo calcula en el momento muestra lo mismo que la que
    lee el guardado. Redondear directo puede cambiar el último decimal:
    0,0928497 se guarda como 0,092850 y se ve como 0,0929, no como 0,0928.
    """
    return cuatro_decimales(_redondear(r2, SEIS_DECIMALES))


def texto_ecuacion(recta):
    """Texto de la ecuación. Recibe la recta o la proyección guardada (usa a y b)."""
    signo = "−" if recta.b < 0 else "+"
    return f"Y = {cuatro_decimales(recta.a)} {signo} {cuatro_decimales(abs(recta.b))}X"
