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

Caso 3 (empresa ficticia de la guia del docente) tambien trae solo el total de
cada trimestre. Se reparte igual: 40 %, 30 % y 20 %, con el remanente en D. Ese
desglose tambien es derivado, y la participacion queda en modo MANUAL.

Al final crea un usuario por rol (HU-01, TI-01.5): superadmin_prueba,
contador_prueba (con todas las empresas de los casos) y gerente_prueba (con el
Caso 1). El repositorio es publico: las contrasenas no estan en este archivo,
se piden al ejecutarlo. Si el usuario ya existe, no se toca. Este script no se
corre en el servidor de Render.

Los descuentos por linea y periodo (HU-29) se guardan por numero de periodo
proyectado: Caso 1, Damas 5 % en julio (X = 7), Caballeros 4 % y Niños 3 % en
agosto (X = 8); Caso 2, Snacks 10 % en X = 8; Caso 3 sin descuentos. Como el
script no modifica una empresa que ya existe, en una base ya cargada se
registran desde la pantalla de descuentos.

La disponibilidad (HU-28, CP-13) tambien va por numero de periodo proyectado:
Caso 1, 1 300 en X = 6, 7 y 8; Caso 2, 320 en X = 7 a 10. En una base ya cargada
se registra desde la pantalla de disponibilidad.

Las empresas de CP-15, CP-16 y CP-17 (HU-33) tienen lineas o grupos sin ventas.
Como el script tampoco modifica un usuario que ya existe, en una base ya cargada
las ve un superadministrador, o se asignan a contador_prueba desde el admin.
"""

from decimal import Decimal
from getpass import getpass

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Q

from core.models import Empresa, PerfilUsuario, Rol
from core.servicios import (
    asignar_empresa,
    buscar_usuario,
    agregar_periodo,
    crear_categoria,
    crear_empresa,
    crear_producto,
    guardar_descuentos,
    guardar_disponibilidad,
    guardar_participacion_manual,
    guardar_precios,
)


def _cargar_empresa(nombre, unidad, tipo_periodo, lineas, historial, precios=None,
                    participacion=None, ajustes=None, descuentos=None, disponibilidad=None):
    """Crea una empresa completa a partir de datos simples.

    lineas: lista de (categoria, [productos]); una categoria sin productos es una linea.
    historial: lista de (etiqueta, {nombre_linea: unidades}); nombre_linea es
        "Categoria" o "Categoria / Producto".
    precios: {nombre_linea: "precio"}.
    participacion: {nombre_linea o nombre_categoria: "fraccion"} (modo MANUAL).
    ajustes: campos del presupuesto (horizonte, porcentaje_contado, a_referencia...).
    descuentos: {(nombre_linea, numero_periodo): "porcentaje"} (HU-29).
    disponibilidad: {numero_periodo: unidades} (HU-28).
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

        if descuentos:
            guardar_descuentos(
                presupuesto,
                {
                    (*claves[linea], numero): Decimal(valor)
                    for (linea, numero), valor in descuentos.items()
                },
            )

        if disponibilidad:
            guardar_disponibilidad(presupuesto, disponibilidad)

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


def _varias_lineas(etiquetas, ventas):
    """Historial de varias lineas. ventas: {nombre_linea: [unidades por periodo]}."""
    return [
        (etiqueta, {linea: unidades[i] for linea, unidades in ventas.items()})
        for i, etiqueta in enumerate(etiquetas)
    ]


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
    descuentos={("Damas", 7): "5", ("Caballeros", 8): "4", ("Niños", 8): "3"},
    disponibilidad={6: 1300, 7: 1300, 8: 1300},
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
    descuentos={("Snacks", 8): "10"},
    disponibilidad={7: 320, 8: 320, 9: 320, 10: 320},
)

# Caso 3: empresa ficticia de la guia (cuatro lineas sin productos, trimestral). CP-18.
_cargar_empresa(
    "Caso 3 - Empresa de la guia",
    "unidades",
    "TRIMESTRAL",
    lineas=[("A", []), ("B", []), ("C", []), ("D", [])],
    historial=[
        # Totales del enunciado: 210, 230, 228, 255, 270 y 281 (los mismos del Caso 2).
        ("T1", {"A": 84, "B": 63, "C": 42, "D": 21}),
        ("T2", {"A": 92, "B": 69, "C": 46, "D": 23}),
        ("T3", {"A": 91, "B": 68, "C": 46, "D": 23}),
        ("T4", {"A": 102, "B": 77, "C": 51, "D": 25}),
        ("T5", {"A": 108, "B": 81, "C": 54, "D": 27}),
        ("T6", {"A": 112, "B": 84, "C": 56, "D": 29}),
    ],
    precios={"A": "12.50", "B": "8.00", "C": "20.00", "D": "5.75"},
    participacion={"A": "0.40", "B": "0.30", "C": "0.20", "D": "0.10"},
    ajustes={"horizonte": 4},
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

# CP-15: ventas totales de 100, 100 y 0; participacion 50 %, 50 % y 0 %.
_cargar_empresa("CP-15 - Una de tres sin ventas", "unidades", "MENSUAL",
                lineas=[("A", []), ("B", []), ("C", [])],
                historial=_varias_lineas(M, {"A": [20] * 5, "B": [20] * 5, "C": [0] * 5}))

# CP-16: ventas totales de 1, 1, 4 y 0; el remanente va a C, la ultima con ventas.
_cargar_empresa("CP-16 - Una de cuatro sin ventas", "unidades", "MENSUAL",
                lineas=[("A", []), ("B", []), ("C", []), ("D", [])],
                historial=_varias_lineas(M, {
                    "A": [0, 0, 0, 0, 1], "B": [0, 0, 0, 1, 0], "C": [0, 1, 1, 1, 1], "D": [0] * 5,
                }))

# CP-17: todas las lineas en 0; participacion 0 % y no se puede distribuir.
_cargar_empresa("CP-17 - Empresa sin ventas", "unidades", "MENSUAL",
                lineas=[("A", []), ("B", [])],
                historial=_varias_lineas(M, {"A": [0] * 5, "B": [0] * 5}))

# Criterio 2 de HU-33 (PA-33.2 d): A vende, y B y sus dos productos quedan en 0 %.
_cargar_empresa("CP-17 - Grupo sin ventas", "unidades", "MENSUAL",
                lineas=[("A", []), ("B", ["P1", "P2"])],
                historial=_varias_lineas(M, {"A": [10] * 5, "B / P1": [0] * 5, "B / P2": [0] * 5}))



# Usuarios de prueba, uno por rol (HU-01, TI-01.5).


def _crear_usuario(nombre, rol, empresas):
    if buscar_usuario(nombre) is not None:
        print(f"Ya existe, no se modifica: usuario {nombre}")
        return
    clave = getpass(f"Contraseña para {nombre} (vacía para no crearlo): ")
    if not clave:
        print(f"No se creó: usuario {nombre}")
        return
    es_superadmin = rol == Rol.SUPERADMIN
    with transaction.atomic():
        usuario = get_user_model().objects.create_user(
            username=nombre, password=clave, is_staff=es_superadmin, is_superuser=es_superadmin,
        )
        PerfilUsuario.objects.create(usuario=usuario, rol=rol, debe_cambiar_clave=False)
        for empresa in empresas:
            asignar_empresa(usuario, empresa)
    print(f"Creado: usuario {nombre} ({rol.label}, {len(empresas)} empresas)")


empresas_casos = list(Empresa.objects.filter(Q(nombre__startswith="Caso ") | Q(nombre__startswith="CP-")))
_crear_usuario("superadmin_prueba", Rol.SUPERADMIN, [])
_crear_usuario("contador_prueba", Rol.CONTADOR, empresas_casos)
_crear_usuario("gerente_prueba", Rol.GERENTE,
               [e for e in empresas_casos if e.nombre == "Caso 1 - Calzados Andinos"])

print("Casos de prueba listos.")
