"""Servicios de core: leen y guardan datos con los modelos.

La lógica que necesitan por igual la web y la futura API va aquí, para que
no se copie. El cálculo no se hace aquí: se llama a calculos (regla 3.3).
"""

from decimal import Decimal

from django.db import transaction
from django.db.models import Sum

from calculos.servicios import (
    CUATRO_DECIMALES,
    ParticipacionInvalida,
    calcular_participacion,
    validar_participacion_manual,
)

from .models import ParticipacionManual, Presupuesto, VentaHistorica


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
    lanza ParticipacionInvalida y no cambia nada.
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

    with transaction.atomic():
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
