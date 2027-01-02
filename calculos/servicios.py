"""Recta por mínimos cuadrados (HU-08, pasos 1 a 4 de la sección 5 del PLAN).

Funciones puras: reciben números y devuelven resultados, sin consultar la
base de datos. La web y la API las llaman, nunca las copian (regla 3.3).
Todo se calcula con Decimal; nunca se acepta float.
"""

import re
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal

# Paso 1: con menos periodos no se calcula la recta.
MINIMO_PERIODOS = 5

CUATRO_DECIMALES = Decimal("0.0001")


class HistorialInvalido(ValueError):
    """Bloquea el cálculo. Su mensaje es el motivo que se muestra al usuario."""


@dataclass(frozen=True)
class Recta:
    """Resultado de los pasos 2 y 3. a y b van sin redondear."""

    n: int
    suma_x: Decimal
    suma_y: Decimal
    suma_x2: Decimal
    suma_xy: Decimal
    a: Decimal
    b: Decimal


def validar_historial(numeros):
    """Paso 1: los periodos deben ser 1, 2, ... n, con n >= MINIMO_PERIODOS.

    Recibe los números de periodo (X) en orden. No devuelve nada si el
    historial es válido; si no, lanza HistorialInvalido con el motivo.
    """
    numeros = list(numeros)
    if len(numeros) < MINIMO_PERIODOS:
        raise HistorialInvalido(
            f"Se necesitan al menos {MINIMO_PERIODOS} periodos de historial "
            f"para calcular la recta; hay {len(numeros)}."
        )
    if numeros != list(range(1, len(numeros) + 1)):
        raise HistorialInvalido(
            "Los periodos deben ser consecutivos desde 1, sin huecos."
        )


def serie_total(lineas):
    """Paso 1: Y de cada periodo = suma de las unidades de todas las líneas.

    Recibe una lista por línea (producto, o categoría sin productos), con
    sus unidades en orden de periodo. Todas deben tener los mismos periodos.
    """
    lineas = [list(linea) for linea in lineas]
    if len({len(linea) for linea in lineas}) > 1:
        raise HistorialInvalido(
            "Todas las líneas deben tener los mismos periodos."
        )
    return [sum(valores) for valores in zip(*lineas)]


def _a_decimal(valor):
    """Convierte a Decimal sin pasar por float (regla 3.3)."""
    if isinstance(valor, float):
        raise TypeError("El cálculo usa Decimal o enteros, nunca float.")
    return Decimal(valor)


def calcular_recta(y):
    """Pasos 2 y 3: sumatorias, pendiente b e intercepto a, con X = 1 ... n.

    b = (n·ΣXY − ΣX·ΣY) / (n·ΣX² − (ΣX)²)
    a = (ΣY − b·ΣX) / n

    El denominador nunca es 0: con X consecutiva y n >= 5 siempre es positivo.
    """
    valores_y = [_a_decimal(valor) for valor in y]
    n = len(valores_y)
    valores_x = [Decimal(x) for x in range(1, n + 1)]
    validar_historial(range(1, n + 1))

    suma_x = sum(valores_x, Decimal(0))
    suma_y = sum(valores_y, Decimal(0))
    suma_x2 = sum((x * x for x in valores_x), Decimal(0))
    suma_xy = sum((x * y for x, y in zip(valores_x, valores_y)), Decimal(0))

    b = (n * suma_xy - suma_x * suma_y) / (n * suma_x2 - suma_x * suma_x)
    a = (suma_y - b * suma_x) / n

    return Recta(
        n=n,
        suma_x=suma_x,
        suma_y=suma_y,
        suma_x2=suma_x2,
        suma_xy=suma_xy,
        a=a,
        b=b,
    )


def _con_cuatro_decimales(valor):
    """Texto con 4 decimales, redondeo aritmético (0,5 sube) y coma decimal."""
    return str(valor.quantize(CUATRO_DECIMALES, rounding=ROUND_HALF_UP)).replace(".", ",")


def interpretar_recta(b):
    """Paso 4: interpretación de la pendiente.

    "Cada periodo se venden en promedio b unidades más (o menos si b es
    negativa)". Con b = 0 se usa el mismo texto del PLAN hasta que el
    Product Owner responda D-A1.
    """
    b = _a_decimal(b)
    sentido = "menos" if b < 0 else "más"
    return (
        f"Cada periodo se venden en promedio {_con_cuatro_decimales(abs(b))} "
        f"unidades {sentido}."
    )


# Confiabilidad (HU-11, paso 5 de la sección 5 del PLAN).


def valores_tendencia(a, b, n):
    """Lo que marca la recta en cada periodo: Ŷ = a + b·X para X = 1 ... n.

    Devuelve Decimal sin redondear. Con la n del historial sirve para el R² y
    para la tendencia que entrega la API; con n más el horizonte da la recta
    completa del gráfico (HU-10).
    """
    a = _a_decimal(a)
    b = _a_decimal(b)
    return [a + b * x for x in range(1, n + 1)]


def redondear_unidades(valor):
    """Unidades enteras con redondeo aritmético, igual que Excel.

    0,5 sube; con negativos, -2,5 da -3. La usan proyectar y la tendencia.
    Primero redondea a 15 decimales, porque un 92,5 exacto puede llegar como
    92,4999...96 y bajaría a 92 (F-A14).
    """
    valor = _a_decimal(valor).quantize(QUINCE_DECIMALES, rounding=ROUND_HALF_UP)
    return int(valor.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


# Límites que dio el Product Owner (17/12/2026).
R2_MINIMO_ALTA = Decimal("0.90")
R2_MINIMO_MEDIA = Decimal("0.70")

# Decimal trabaja con 28 cifras: un R² de 0,90 exacto puede quedar en
# 0,8999...9. Compararlo con 15 decimales borra ese error.
QUINCE_DECIMALES = Decimal("1E-15")


@dataclass(frozen=True)
class ResultadoR2:
    """Resultado del paso 5. r2 va sin redondear, o en None si no aplica."""

    suma_residuos: Decimal
    suma_total: Decimal
    r2: Decimal | None
    confiabilidad: str


def clasificar_confiabilidad(r2):
    """Nivel del R²: ALTA desde 0,90, MEDIA desde 0,70 y BAJA si es menor.

    Recibe el R² sin redondear, o None si no aplica. Los textos que devuelve
    son los valores de Proyeccion.Confiabilidad, en core.
    """
    if r2 is None:
        return "NO_APLICA"
    r2 = _a_decimal(r2).quantize(QUINCE_DECIMALES, rounding=ROUND_HALF_UP)
    if r2 >= R2_MINIMO_ALTA:
        return "ALTA"
    if r2 >= R2_MINIMO_MEDIA:
        return "MEDIA"
    return "BAJA"


def calcular_r2(y, a, b):
    """Paso 5: R² = 1 − Σ(Y − Ŷ)² / Σ(Y − Ȳ)² y su nivel de confiabilidad.

    y son las ventas de cada periodo; a y b, las de calcular_recta, sin
    redondear. Si todas las ventas son iguales, Σ(Y − Ȳ)² es 0 y el R² no
    aplica. Si varían y b = 0, las dos sumas son iguales y el R² es 0.
    """
    valores = [_a_decimal(valor) for valor in y]
    promedio = sum(valores, Decimal(0)) / len(valores)
    tendencia = valores_tendencia(a, b, len(valores))

    suma_residuos = sum(
        ((valor - marcado) ** 2 for valor, marcado in zip(valores, tendencia)), Decimal(0)
    )
    suma_total = sum(((valor - promedio) ** 2 for valor in valores), Decimal(0))
    r2 = None if suma_total == 0 else 1 - suma_residuos / suma_total
    return ResultadoR2(
        suma_residuos=suma_residuos,
        suma_total=suma_total,
        r2=r2,
        confiabilidad=clasificar_confiabilidad(r2),
    )


# Participación (HU-12, paso 7 de la sección 5 del PLAN).

UNO = Decimal("1")


class ParticipacionInvalida(ValueError):
    """La participación no se puede obtener o no se acepta. El mensaje es el motivo."""


def _porcentaje_con_dos_decimales(fraccion):
    """0.95 -> '95,00 %' (redondeo aritmético y coma decimal)."""
    valor = (fraccion * 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return f"{str(valor).replace('.', ',')} %"


def ultima_con_ventas(unidades):
    """Posición de la última línea con ventas mayores que 0, o None si ninguna vendió.

    Es la línea que recibe el remanente (HU-33). La usan calcular_participacion
    y la pantalla de participación, para que las dos señalen la misma.
    """
    return max((i for i, valor in enumerate(unidades) if valor > 0), default=None)


def calcular_participacion(unidades):
    """Participación calculada de las líneas de un grupo.

    Recibe las unidades totales de cada línea del grupo (categorías sobre la
    empresa, o productos sobre su categoría), ya ordenadas: la última es la
    de mayor orden y, si empatan, la de mayor id. Cada línea se redondea a 4
    decimales, menos la última con ventas, que recibe 1 menos la suma de las
    demás: así el grupo suma exactamente 1. Las líneas sin ventas quedan en 0;
    si ninguna vendió, el grupo entero queda en 0, sin error (HU-33).
    """
    valores = [_a_decimal(valor) for valor in unidades]
    partes = [Decimal("0.0000")] * len(valores)
    ultima = ultima_con_ventas(valores)
    if ultima is None:
        return partes

    total = sum(valores, Decimal(0))
    for i in range(ultima):
        partes[i] = (valores[i] / total).quantize(CUATRO_DECIMALES, rounding=ROUND_HALF_UP)
    partes[ultima] = (UNO - sum(partes, Decimal(0))).quantize(CUATRO_DECIMALES)
    if partes[ultima] < 0:
        raise ParticipacionInvalida(
            "Por el redondeo, la última línea del grupo quedaría con "
            "participación negativa; use la participación manual."
        )
    return partes


def validar_participacion_manual(porcentajes):
    """Los porcentajes manuales de un grupo (en fracción) deben sumar exactamente 1."""
    suma = sum((_a_decimal(valor) for valor in porcentajes), Decimal(0))
    if suma != UNO:
        raise ParticipacionInvalida(
            "Los porcentajes deben sumar 100 %; suman "
            f"{_porcentaje_con_dos_decimales(suma)}."
        )


# Proyección (HU-09, paso 6 de la sección 5 del PLAN).

HORIZONTE_MINIMO = 1
HORIZONTE_MAXIMO = 12
HORIZONTE_POR_DEFECTO = 3

AVISO_INCERTIDUMBRE = "Mientras más lejana es la proyección, mayor es la incertidumbre."


class HorizonteInvalido(ValueError):
    """El horizonte no es un entero de 1 a 12. El mensaje es el motivo."""


@dataclass(frozen=True)
class ValorProyectado:
    """Unidades proyectadas de un periodo. unidades puede ser negativo."""

    numero: int
    unidades: int
    etiqueta: str


# Nombres de los periodos proyectados (HU-11, TI-11.3).

MESES = (
    "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
)

# Lo que admite el campo donde se guarda el nombre (DetalleProyeccion.etiqueta).
LARGO_ETIQUETA = 60


def _mes_siguiente(mes):
    """JUNIO después de MAYO, Jun después de May; None si no es un mes."""
    for nombres in (MESES, [nombre[:3] for nombre in MESES]):
        if mes.lower() in nombres:
            siguiente = nombres[(nombres.index(mes.lower()) + 1) % len(MESES)]
            if mes.isupper():
                return siguiente.upper()
            return siguiente.capitalize() if mes[0].isupper() else siguiente
    return None


def _trimestre_siguiente(etiqueta):
    """T1 2026 después de T4 2025; None si no es un trimestre con su año.

    Reconoce "T", "Q" o "Trimestre", un número del 1 al 4 y un año de cuatro
    cifras. Conserva las mayúsculas y los espacios.
    """
    partes = re.fullmatch(r"((?:T|Q|Trimestre) *)([1-4])( +)([0-9]{4})", etiqueta, re.IGNORECASE)
    if not partes:
        return None
    texto, numero, espacio, anio = partes.groups()
    if numero != "4":
        return f"{texto}{int(numero) + 1}{espacio}{anio}"
    # Después del cuarto empieza otro año, que también debe tener cuatro cifras.
    return f"{texto}1{espacio}{int(anio) + 1:04}" if anio != "9999" else None


def _etiqueta_siguiente(etiqueta):
    """El nombre que sigue a uno dado, o None si no reconoce su forma.

    Reconoce un mes, completo o de tres letras, solo o con un año de cuatro
    cifras; un trimestre con su año (_trimestre_siguiente); y un texto con un
    solo número, al final, que conserva sus ceros (T10 después de T09). Con
    otro número además del final no sigue: después de 2026-12 daría 2026-13,
    que no existe.
    """
    partes = re.fullmatch(r"([A-Za-z]+)(?: ([0-9]{4}))?", etiqueta)
    mes = _mes_siguiente(partes[1]) if partes else None
    if mes and partes[2]:
        # Al llegar a enero empieza otro año.
        anio = int(partes[2]) + (1 if mes[:3].lower() == "ene" else 0)
        return f"{mes} {anio}"
    if mes:
        return mes
    partes = re.fullmatch(r"([^0-9]*)([0-9]+)", etiqueta)
    if partes:
        texto, numero = partes.groups()
        return texto + str(int(numero) + 1).zfill(len(numero))
    return _trimestre_siguiente(etiqueta)


def etiquetas_siguientes(etiquetas, n, h):
    """Paso 6: nombres de los periodos n+1 ... n+h, según los del historial.

    etiquetas son los nombres del historial, en orden. Solo se continúan si el
    último es de verdad el que sigue al penúltimo, sin mirar las mayúsculas; si
    no, queda "Periodo" y su número. También queda así un nombre que no entre
    en LARGO_ETIQUETA. Los nuevos se escriben como el último.
    """
    nombres = [f"Periodo {numero}" for numero in range(n + 1, n + h + 1)]
    if not etiquetas or len(etiquetas) < 2:
        return nombres
    penultima, ultima = etiquetas[-2:]
    esperada = _etiqueta_siguiente(penultima)
    if esperada is None or esperada.lower() != ultima.lower():
        return nombres
    for posicion in range(h):
        ultima = _etiqueta_siguiente(ultima)
        if ultima is None:
            break
        if len(ultima) <= LARGO_ETIQUETA:
            nombres[posicion] = ultima
    return nombres


def proyectar(a, b, n, h, etiquetas=None):
    """Paso 6: unidades = redondeo(a + b·X) para X = n+1 ... n+h.

    a y b llegan sin redondear, tal como los da calcular_recta. El redondeo
    es aritmético (0,5 sube; con negativos, -2,5 da -3, igual que Excel).
    0 es válido y los negativos no se reemplazan por 0.

    etiquetas son los nombres del historial, en orden: cada periodo lleva el
    que sigue (etiquetas_siguientes). Sin ellos, "Periodo" y su número.
    """
    if (
        not isinstance(h, int)
        or isinstance(h, bool)
        or not HORIZONTE_MINIMO <= h <= HORIZONTE_MAXIMO
    ):
        raise HorizonteInvalido(
            f"El horizonte debe ser de {HORIZONTE_MINIMO} a {HORIZONTE_MAXIMO} periodos."
        )
    a = _a_decimal(a)
    b = _a_decimal(b)
    nombres = etiquetas_siguientes(etiquetas, n, h)
    return [
        ValorProyectado(numero, redondear_unidades(a + b * numero), nombre)
        for numero, nombre in enumerate(nombres, start=n + 1)
    ]


def proyeccion_valida(valores):
    """Una proyección es válida si ninguna unidad es negativa (0 es válido)."""
    return all(valor.unidades >= 0 for valor in valores)


def advertencias_proyeccion(valores):
    """Un texto por cada periodo con unidades negativas."""
    return [
        f"El periodo X = {valor.numero} da {valor.unidades} unidades: no se "
        "reemplaza por 0 y la proyección no se guarda como válida."
        for valor in valores
        if valor.unidades < 0
    ]


# Distribución (HU-13, paso 8 de la sección 5 del PLAN).


class DistribucionInvalida(ParticipacionInvalida):
    """Las unidades no se pueden repartir. El mensaje es el motivo."""


@dataclass(frozen=True)
class LineaReparto:
    """Una categoría o un producto, con lo necesario para repartir.

    participacion es la fracción sobre su grupo (paso 7) y unidades_vendidas,
    el total del historial. nombre solo se usa en los mensajes. productos
    queda vacío si la línea es la categoría.
    """

    nombre: str
    participacion: Decimal
    unidades_vendidas: int
    productos: list["LineaReparto"] = field(default_factory=list)


def _repartir_grupo(unidades, lineas, calculada, prefijo=""):
    """Reparte unidades entre las líneas de un grupo, en su orden.

    En modo calculado solo participan las líneas con ventas; en modo manual,
    las que tienen un porcentaje mayor que 0. Las demás reciben 0. Cada una
    recibe redondeo(unidades × participación), salvo la última que participa,
    que recibe el remanente. prefijo es el nombre de la categoría en los
    mensajes.
    """
    participan = [
        i
        for i, linea in enumerate(lineas)
        if (linea.unidades_vendidas if calculada else linea.participacion) > 0
    ]
    reparto = [0] * len(lineas)
    if not participan:
        return reparto

    *demas, ultima = participan
    total = _a_decimal(unidades)
    for i in demas:
        parte = total * _a_decimal(lineas[i].participacion)
        reparto[i] = int(parte.quantize(UNO, rounding=ROUND_HALF_UP))
    remanente = int(total) - sum(reparto)
    if remanente < 0:
        solucion = (
            "usa la participación manual" if calculada else "corrige los porcentajes"
        )
        raise DistribucionInvalida(
            f"Al repartir {unidades} unidades, «{prefijo}{lineas[ultima].nombre}» "
            f"quedaría con {remanente} por el redondeo; {solucion}."
        )
    reparto[ultima] = remanente
    return reparto


def distribuir(unidades, categorias, calculada):
    """Paso 8: reparte las unidades de un periodo en dos niveles.

    Recibe las unidades del periodo, las categorías en orden (LineaReparto) y
    si la participación es calculada (True) o manual (False). Devuelve, en el
    mismo orden, un par por categoría: sus unidades y la lista de unidades de
    sus productos. En modo calculado, la última línea con ventas se decide por
    unidades_vendidas y no por la participación, que puede quedar en 0,0000 por
    el redondeo. En modo manual, la última es la última con porcentaje mayor
    que 0, y las líneas con 0 % reciben 0.
    Lanza DistribucionInvalida con el motivo si no se puede repartir.
    """
    if not categorias:
        raise DistribucionInvalida(
            "La empresa no tiene categorías entre las que repartir las unidades."
        )
    if calculada and all(categoria.unidades_vendidas == 0 for categoria in categorias):
        raise DistribucionInvalida(
            "La empresa no tiene ventas en el historial, así que no se puede hacer "
            "la distribución calculada; usa la participación manual."
        )

    totales = _repartir_grupo(unidades, categorias, calculada)
    return [
        (total, _repartir_grupo(total, categoria.productos, calculada, f"{categoria.nombre} / "))
        for total, categoria in zip(totales, categorias)
    ]


# Ventas brutas (HU-14, paso 9 de la sección 5 del PLAN).

DOS_DECIMALES = Decimal("0.01")


class PrecioFaltante(ValueError):
    """A una o más líneas les falta el precio: no se calcula ningún monto (D-H6).

    posiciones son los índices, en el orden recibido, de las líneas sin precio.
    """

    def __init__(self, posiciones):
        super().__init__("Falta el precio de una o más líneas.")
        self.posiciones = posiciones


def ventas_brutas(lineas):
    """Paso 9: ventas brutas de las líneas de un periodo.

    lineas es la lista de pares (unidades, precio): unidades entero >= 0 y
    precio Decimal (o un valor que Decimal acepte, nunca float) o None.
    Devuelve (montos, total): cada monto es redondeo(unidades × precio, 2
    decimales) y total es la suma de los montos. Si falta algún precio lanza
    PrecioFaltante con todas las posiciones que faltan, sin montos parciales.
    """
    faltan = []
    valores = []
    for posicion, (unidades, precio) in enumerate(lineas):
        if isinstance(unidades, bool) or not isinstance(unidades, int) or unidades < 0:
            raise ValueError("Las unidades deben ser un número entero mayor o igual a 0.")
        if precio is None:
            faltan.append(posicion)
            continue
        precio = _a_decimal(precio)
        if precio <= 0:
            raise ValueError("El precio debe ser mayor que 0.")
        valores.append((unidades, precio))
    if faltan:
        raise PrecioFaltante(faltan)

    montos = [
        (unidades * precio).quantize(DOS_DECIMALES, rounding=ROUND_HALF_UP)
        for unidades, precio in valores
    ]
    return montos, sum(montos, Decimal("0.00"))


# Contado y crédito (HU-30, paso 11 de la sección 5 del PLAN).


def contado_credito(ventas_netas, porcentaje):
    """Paso 11: separa las ventas netas de un periodo en contado y crédito.

    porcentaje es la parte que se cobra al contado, de 0 a 100, como se guarda
    en Presupuesto (no es una fracción). Contado = redondeo(ventas netas ×
    porcentaje ÷ 100, 2 decimales). El crédito se obtiene restando, no con otro
    redondeo, así los dos suman siempre las ventas netas.
    Devuelve (contado, credito).
    """
    ventas_netas = _a_decimal(ventas_netas)
    contado = (ventas_netas * _a_decimal(porcentaje) / 100).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    return contado, ventas_netas - contado


# Descuentos y ventas netas (HU-29, paso 10 de la sección 5 del PLAN).


def aplicar_descuentos(lineas):
    """Paso 10: descuentos y ventas netas de las líneas de un periodo.

    lineas es la lista de pares (ventas_brutas, porcentaje), con el porcentaje
    de 0 a 100 como se guarda en DescuentoLinea (no es una fracción).
    Descuento = redondeo(ventas brutas × porcentaje ÷ 100, 2 decimales); la
    venta neta se obtiene restando, sin otro redondeo, así neta + descuento es
    siempre la venta bruta. Primero revisa todas las líneas, para no devolver
    resultados parciales.
    Devuelve (descuentos, netas, total_descuentos, total_netas).
    """
    valores = []
    for bruta, porcentaje in lineas:
        if bruta is None:
            raise ValueError("Las ventas brutas deben ser un número mayor o igual a 0.")
        bruta = _a_decimal(bruta)
        if bruta < 0:
            raise ValueError("Las ventas brutas deben ser un número mayor o igual a 0.")
        if porcentaje is None:
            raise ValueError("El descuento debe estar entre 0 % y 100 %.")
        porcentaje = _a_decimal(porcentaje)
        if not 0 <= porcentaje <= 100:
            raise ValueError("El descuento debe estar entre 0 % y 100 %.")
        valores.append((bruta, porcentaje))

    descuentos = [
        (bruta * porcentaje / 100).quantize(DOS_DECIMALES, rounding=ROUND_HALF_UP)
        for bruta, porcentaje in valores
    ]
    netas = [
        (bruta - descuento).quantize(DOS_DECIMALES, rounding=ROUND_HALF_UP)
        for (bruta, _), descuento in zip(valores, descuentos)
    ]
    return descuentos, netas, sum(descuentos, Decimal("0.00")), sum(netas, Decimal("0.00"))


# Cuadre e indicadores (HU-15, paso 13 de la sección 5 del PLAN).

MONTOS_PERIODO = ("ventas_brutas", "descuento", "ventas_netas", "contado", "credito")


def _validar_periodos(periodos):
    """Revisa todos los periodos antes de calcular y devuelve una copia en Decimal.

    Cada periodo lleva unidades, unidades_lineas y los cinco montos. Las
    unidades son enteros >= 0; un monto en None es un dato que falta y se
    conserva así, no pasa a 0.
    """
    revisados = []
    for periodo in periodos:
        for unidades in (periodo["unidades"], *periodo["unidades_lineas"]):
            if isinstance(unidades, bool) or not isinstance(unidades, int) or unidades < 0:
                raise ValueError("Las unidades deben ser un número entero mayor o igual a 0.")
        revisado = {
            "unidades": periodo["unidades"],
            "unidades_lineas": list(periodo["unidades_lineas"]),
        }
        for campo in MONTOS_PERIODO:
            monto = periodo[campo]
            revisado[campo] = None if monto is None else _a_decimal(monto)
        revisados.append(revisado)
    return revisados


def _hay_datos(periodos, campos):
    """Si hay periodos y ninguno tiene vacío alguno de esos campos."""
    return bool(periodos) and all(
        periodo[campo] is not None for periodo in periodos for campo in campos
    )


def controles_cuadre(periodos):
    """Paso 13: comprueba que los resultados del presupuesto cuadran.

    unidades: la suma de las líneas es el total del periodo. descuentos:
    brutas − descuentos = netas. contado_credito: contado + crédito = netas.
    Cada control es True solo si se cumple en todos los periodos, con
    diferencia de 0. Es None si no se puede comprobar: los tres si faltan las
    ventas brutas, los descuentos o las netas, y solo contado_credito si falta
    el contado o el crédito.
    """
    periodos = _validar_periodos(periodos)
    controles = {"unidades": None, "descuentos": None, "contado_credito": None}
    if not _hay_datos(periodos, ("ventas_brutas", "descuento", "ventas_netas")):
        return controles

    controles["unidades"] = all(p["unidades"] == sum(p["unidades_lineas"]) for p in periodos)
    controles["descuentos"] = all(
        p["ventas_brutas"] - p["descuento"] == p["ventas_netas"] for p in periodos
    )
    if _hay_datos(periodos, ("contado", "credito")):
        controles["contado_credito"] = all(
            p["contado"] + p["credito"] == p["ventas_netas"] for p in periodos
        )
    return controles


def _total(periodos, campo):
    """Suma de un campo en todos los periodos, o None si falta en alguno."""
    if not _hay_datos(periodos, (campo,)):
        return None
    return sum(periodo[campo] for periodo in periodos)


def _dividir(numerador, denominador, factor=1):
    """numerador ÷ denominador × factor con 2 decimales; None si falta un dato o divide entre 0."""
    if numerador is None or not denominador:
        return None
    return (Decimal(numerador) * factor / denominador).quantize(
        DOS_DECIMALES, rounding=ROUND_HALF_UP
    )


def indicadores(periodos, ventas_por_categoria):
    """Paso 13: indicadores del presupuesto, sobre los totales de todos los periodos.

    ventas_por_categoria es la lista de pares (nombre, ventas brutas de todos
    los periodos), en el orden de las categorías. Precio promedio = brutas ÷
    unidades; crecimiento = variación de las netas del primer al último
    periodo; % de descuento = descuentos ÷ brutas. Crecimiento y descuento son
    porcentajes. El que no se puede calcular queda en None, nunca en 0. La
    categoría líder es la de mayores ventas brutas; en un empate, la primera.
    """
    periodos = _validar_periodos(periodos)
    por_categoria = [(nombre, _a_decimal(monto)) for nombre, monto in ventas_por_categoria]
    brutas = _total(periodos, "ventas_brutas")

    crecimiento = None
    if len(periodos) > 1 and _hay_datos(periodos, ("ventas_netas",)):
        primera, ultima = periodos[0]["ventas_netas"], periodos[-1]["ventas_netas"]
        crecimiento = _dividir(ultima - primera, primera, 100)

    # max devuelve el primero de los mayores: resuelve el empate por orden.
    lider = max(por_categoria, key=lambda par: par[1])[0] if por_categoria else None
    return {
        "precio_promedio": _dividir(brutas, _total(periodos, "unidades")),
        "crecimiento_ventas_netas": crecimiento,
        "porcentaje_descuento": _dividir(_total(periodos, "descuento"), brutas, 100),
        "categoria_lider": lider,
    }


# Disponibilidad (HU-28, paso 12 de la sección 5 del PLAN).


def comparar_disponibilidad(unidades, disponibilidad):
    """Unidades que faltan en un periodo para cumplir lo proyectado.

    Las dos son enteros >= 0 del total de la empresa. Si alcanza devuelve 0;
    si no hay dato (None) no se compara y devuelve None. Un 0 sí es un dato:
    faltan todas. Las unidades proyectadas no cambian.
    """
    for valor in (unidades, 0 if disponibilidad is None else disponibilidad):
        if isinstance(valor, bool) or not isinstance(valor, int) or valor < 0:
            raise ValueError("Las unidades deben ser un número entero mayor o igual a 0.")
    if disponibilidad is None:
        return None
    return max(unidades - disponibilidad, 0)
