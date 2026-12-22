"""Carga en la base local las empresas de los casos de prueba del PLAN (seccion 6).

Sirve para que los tres integrantes tengan exactamente los mismos datos al
ejecutar las pruebas de aceptacion (PA) en el navegador y en la Sprint Review.
Los datos de los casos solo pueden estar aqui y en las pruebas (CLAUDE.md).

Uso, desde la carpeta predicont (despues de git pull y migrate):

    .venv\\Scripts\\python manage.py shell -c "exec(open('fixtures/cargar_casos_prueba.py', encoding='utf-8').read())"

Se puede correr varias veces: si una empresa con ese nombre ya existe, no se
toca. Para volver a cargar una empresa, eliminala desde el admin y corre de nuevo.

Caso 1 (Calzados Andinos) sale del Excel "Presupuesto_de_Ventas_Calzados_Andinos
grupal.xlsx", hoja Supuestos. El Excel solo trae el total de cada mes; como el
sistema guarda el historial por linea, el total de cada mes se reparte con la
misma participacion del Excel (45 %, 35 % y 20 %, redondeo aritmetico y el
remanente en Niños). Ese desglose es derivado, no viene del enunciado; los
totales mensuales son identicos a los del Excel, asi que la recta y la
proyeccion no cambian. La participacion queda en modo MANUAL con 45/35/20.

Los descuentos por linea y mes del Caso 1 (Damas 5 % en julio, Caballeros 4 %
y Niños 3 % en agosto) y los del Caso 2 se agregaran cuando exista HU-29.
"""

from decimal import Decimal

from django.db import transaction

from core.models import Empresa
from core.servicios import (
    agregar_periodo,
    crear_categoria,
    crear_empresa,
    crear_producto,
    guardar_participacion_manual,
    guardar_precios,
)


def _cargar_empresa(nombre, unidad, tipo_periodo, lineas, historial, precios=None,
                    participacion=None, ajustes=None):
    """Crea una empresa completa a partir de datos simples.

    lineas: lista de (categoria, [productos]); una categoria sin productos es una linea.
    historial: lista de (etiqueta, {nombre_linea: unidades}); nombre_linea es
        "Categoria" o "Categoria / Producto".
    precios: {nombre_linea: "precio"}.
    participacion: {nombre_linea o nombre_categoria: "fraccion"} (modo MANUAL).
    ajustes: campos del presupuesto (horizonte, porcentaje_contado, a_referencia...).
    """
    if Empresa.objects.filter(nombre__iexact=nombre).exists():
        print(f"Ya existe, no se modifica: {nombre}")
        return

    with transaction.atomic():
        empresa = crear_empresa(nombre, unidad, tipo_periodo)
        presupuesto = empresa.presupuestos.get()

        claves = {}
        for nombre_categoria, productos in lineas:
            categoria = crear_categoria(empresa, nombre_categoria)
            claves[nombre_categoria] = (categoria.id, None)
            for nombre_producto in productos:
                producto = crear_producto(categoria, nombre_producto)
                claves[f"{nombre_categoria} / {nombre_producto}"] = (categoria.id, producto.id)

        for etiqueta, unidades in historial:
            agregar_periodo(
                presupuesto,
                etiqueta,
                {claves[linea]: valor for linea, valor in unidades.items()},
            )

        if precios:
            guardar_precios(
                presupuesto,
                {claves[linea]: Decimal(valor) for linea, valor in precios.items()},
            )

        if participacion:
            guardar_participacion_manual(
                presupuesto,
                {claves[linea]: Decimal(valor) for linea, valor in participacion.items()},
            )
            presupuesto.refresh_from_db()

        if ajustes:
            for campo, valor in ajustes.items():
                setattr(presupuesto, campo, valor)
            presupuesto.save()

    print(f"Cargada: {nombre} ({len(historial)} periodos)")


def _una_linea(etiquetas, unidades):
    """Historial de una sola categoria "General"."""
    return [(etiqueta, {"General": valor}) for etiqueta, valor in zip(etiquetas, unidades)]


MESES = ["Enero", "Febrero", "Marzo", "Abril", "Mayo"]
M = ["M1", "M2", "M3", "M4", "M5"]

# Caso 1: Calzados Andinos (impar, mensual). CP-01, CP-03, CP-04 (referencia 766), HU-12 manual.
_cargar_empresa(
    "Caso 1 - Calzados Andinos",
    "pares",
    "MENSUAL",
    lineas=[("Damas", []), ("Caballeros", []), ("Niños", [])],
    historial=[
        # Totales del Excel: 850, 920, 980, 1080 y 1170.
        ("Enero", {"Damas": 383, "Caballeros": 298, "Niños": 169}),
        ("Febrero", {"Damas": 414, "Caballeros": 322, "Niños": 184}),
        ("Marzo", {"Damas": 441, "Caballeros": 343, "Niños": 196}),
        ("Abril", {"Damas": 486, "Caballeros": 378, "Niños": 216}),
        ("Mayo", {"Damas": 527, "Caballeros": 410, "Niños": 233}),
    ],
    precios={"Damas": "38.00", "Caballeros": "45.00", "Niños": "28.00"},
    participacion={"Damas": "0.45", "Caballeros": "0.35", "Niños": "0.20"},
    ajustes={
        "horizonte": 3,
        "porcentaje_contado": Decimal("60.00"),
        "a_referencia": Decimal("766"),
        "b_referencia": Decimal("80"),
    },
)

# Caso 2: distribuidora ficticia (par, trimestral, con productos). CP-02, CP-03, CP-07.
_JUGO = [84, 92, 91, 102, 108, 112]
_AGUA = [42, 46, 46, 51, 54, 57]
_SNACKS = [84, 92, 91, 102, 108, 112]
_cargar_empresa(
    "Caso 2 - Distribuidora",
    "unidades",
    "TRIMESTRAL",
    lineas=[("Bebidas", ["Jugo", "Agua"]), ("Snacks", [])],
    historial=[
        (f"T{i + 1}", {"Bebidas / Jugo": j, "Bebidas / Agua": a, "Snacks": s})
        for i, (j, a, s) in enumerate(zip(_JUGO, _AGUA, _SNACKS))
    ],
    precios={"Bebidas / Jugo": "1.25", "Bebidas / Agua": "0.80", "Snacks": "2.10"},
    ajustes={"horizonte": 4, "porcentaje_contado": Decimal("70.00")},
)

# CP-04: historial con 4 periodos; bloquea el calculo de la recta.
_cargar_empresa("CP-04 - Historial corto", "unidades", "MENSUAL",
                lineas=[("General", [])], historial=_una_linea(MESES, [850, 920, 980, 1080]))

# CP-05: proyeccion negativa (0, -100 y -200); no se guarda.
_cargar_empresa("CP-05 - Ventas en baja", "unidades", "MENSUAL",
                lineas=[("General", [])], historial=_una_linea(M, [500, 400, 300, 200, 100]))

# CP-06: confiabilidad Media (R2 0,8705) y Baja (R2 0,5814), para HU-11.
_cargar_empresa("CP-06 - Confiabilidad media", "unidades", "MENSUAL",
                lineas=[("General", [])], historial=_una_linea(M, [100, 115, 110, 130, 135]))
_cargar_empresa("CP-06 - Confiabilidad baja", "unidades", "MENSUAL",
                lineas=[("General", [])], historial=_una_linea(M, [200, 230, 210, 250, 240]))

# CP-14: ventas constantes; b = 0 y R2 no aplica.
_cargar_empresa("CP-14 - Ventas constantes", "unidades", "MENSUAL",
                lineas=[("General", [])], historial=_una_linea(M, [100] * 5))

print("Casos de prueba listos.")
