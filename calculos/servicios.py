"""Recta por mínimos cuadrados (HU-08, pasos 1 a 4 de la sección 5 del PLAN).

Funciones puras: reciben números y devuelven resultados, sin consultar la
base de datos. La web y la API las llaman, nunca las copian (regla 3.3).
Todo se calcula con Decimal; nunca se acepta float.
"""

from dataclasses import dataclass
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
