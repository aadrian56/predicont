"""Arma el reporte del resumen en PDF (HU-17).

Recibe los datos de _datos_reporte (web/views.py), que ya son textos con
formato: aquí no se lee la base de datos ni se calcula nada.
"""

import re
from io import BytesIO
from itertools import groupby
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.graphics.shapes import Circle, Drawing, Group, Line, Polygon, Rect, String
from reportlab.lib.colors import HexColor, white
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    BaseDocTemplate,
    CondPageBreak,
    Frame,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
)

# La letra de la web. ReportLab no lee .woff2, por eso está también en .ttf.
FUENTES = Path(__file__).resolve().parent / 'static' / 'web' / 'fuentes'
NORMAL, NEGRITA = 'Bricolage', 'Bricolage-Negrita'
RESERVA = 'Vera'  # Viene con ReportLab: para las letras que no tiene la nuestra.
pdfmetrics.registerFont(TTFont(NORMAL, FUENTES / 'bricolage-grotesque-400.ttf'))
pdfmetrics.registerFont(TTFont(NEGRITA, FUENTES / 'bricolage-grotesque-700.ttf'))
pdfmetrics.registerFont(TTFont(RESERVA, 'Vera.ttf'))

# Los colores de la web (estilos.css).
TEXTO, SUAVE, BORDE = HexColor('#1f201e'), HexColor('#6b6a63'), HexColor('#e6e4dc')
AVISO, AVISO_BORDE = HexColor('#fdfbe0'), HexColor('#efe9a6')
EJE, RECTA, AMARILLO = HexColor('#9a988f'), HexColor('#7a7400'), HexColor('#f2e600')

# Medidas en puntos: 72 son una pulgada.
MARGEN = 36
PIE = 44  # Lugar para el pie de la hoja.
LETRA = 9
AIRE = 12  # Espacio a los lados del texto de una celda, sumados.
ANCHO_NOMBRE = 90  # Mínimo para la columna del nombre de un periodo.
ANCHO_TITULO_COLUMNA = 80  # Un título de columna más largo baja a otra línea.

# Medidas del gráfico, en las unidades del dibujo de la web.
LETRA_GRAFICO = 13
ALTO_LEYENDA = 30


def _estilo(nombre, **cambios):
    base = {'fontName': NORMAL, 'fontSize': LETRA, 'leading': 12, 'textColor': TEXTO}
    return ParagraphStyle(nombre, **{**base, **cambios})


CUERPO = _estilo('cuerpo')
PRODUCTO = _estilo('producto', leftIndent=14)
TOTAL = _estilo('total', fontName=NEGRITA)
SECUNDARIO = _estilo('secundario', textColor=SUAVE)
COLUMNA = _estilo('columna', textColor=SUAVE)
COLUMNA_NUMERO = _estilo('columna-numero', textColor=SUAVE, alignment=TA_RIGHT)
EMPRESA = _estilo('empresa', fontSize=20, leading=25, spaceAfter=4)
TITULO = _estilo('titulo', fontSize=13, leading=17, spaceAfter=4)
DESTACADO = _estilo('destacado', fontSize=14, leading=18)


def _texto(texto):
    """Un texto listo para un Paragraph.

    ReportLab entiende etiquetas como <b>: lo que escribió el usuario se limpia
    para que salga tal cual. Los números no se parten en su espacio de miles, y
    lo que no está en la letra de la web se escribe con la de reserva.
    """
    texto = re.sub(r'(?<=\d) (?=\d)', '\xa0', texto)
    letras = pdfmetrics.getFont(NORMAL).face.charToGlyph
    partes = []
    for conocida, grupo in groupby(texto, lambda letra: ord(letra) in letras):
        parte = escape(''.join(grupo))
        partes.append(parte if conocida else f'<font name="{RESERVA}">{parte}</font>')
    return ''.join(partes)


def _parrafo(texto, estilo=CUERPO):
    return Paragraph(_texto(texto), estilo)


def _en_mayuscula(texto):
    return texto[:1].upper() + texto[1:]


def _ancho(textos):
    """Lo que ocupa el texto más largo de una columna. Se mide en negrita, que es la más ancha."""
    return max(pdfmetrics.stringWidth(texto, NEGRITA, LETRA) for texto in textos) + AIRE


# Tabla por periodo y tamaño de la hoja


def _titulos_periodo(datos):
    return ['Periodo', _en_mayuscula(datos['empresa'].unidad_medida), 'Ventas brutas',
            'Descuentos', 'Ventas netas', 'Contado', 'Crédito']


def _filas_periodo(datos):
    """Una fila por periodo y la del total."""
    filas = [[fila['etiqueta'], fila['unidades'], *fila['montos']] for fila in datos['filas']]
    return [*filas, ['Total', datos['total_unidades'], *datos['total_montos']]]


def _anchos_periodo(datos):
    """El ancho mínimo de cada columna, con los números que tiene de verdad."""
    titulos = _titulos_periodo(datos)[1:]
    columnas = list(zip(*_filas_periodo(datos)))[1:]
    return [ANCHO_NOMBRE] + [
        max(_ancho(columna), min(_ancho([titulo]), ANCHO_TITULO_COLUMNA))
        for titulo, columna in zip(titulos, columnas)
    ]


def _hoja(datos):
    """A4 vertical, u horizontal si la tabla por periodo no entra en la vertical."""
    entra = sum(_anchos_periodo(datos)) <= A4[0] - 2 * MARGEN
    return A4 if entra else landscape(A4)


# Piezas


def _tabla(titulos, filas, anchos, total=True, estilos=None):
    """Una tabla que repite sus títulos en cada hoja. Con total, la última fila lo destaca.

    La primera columna es un nombre, que baja de línea si no entra; las demás
    son números. estilos es el de cada nombre, si no son todos iguales.
    """
    encabezado = [
        _parrafo(titulo, COLUMNA_NUMERO if columna else COLUMNA)
        for columna, titulo in enumerate(titulos)
    ]
    estilos = list(estilos or [CUERPO] * len(filas))
    if total:
        estilos[-1] = TOTAL
    cuerpo = [[_parrafo(fila[0], estilo), *fila[1:]] for fila, estilo in zip(filas, estilos)]
    formato = [
        ('FONT', (0, 0), (-1, -1), NORMAL, LETRA),
        ('TEXTCOLOR', (0, 0), (-1, -1), TEXTO),
        ('ALIGN', (1, 0), (-1, -1), 'RIGHT'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('LEFTPADDING', (0, 0), (-1, -1), AIRE / 2),
        ('RIGHTPADDING', (0, 0), (-1, -1), AIRE / 2),
        ('LINEBELOW', (0, 0), (-1, -1), 0.5, BORDE),
    ]
    if total:
        formato += [
            ('FONT', (0, -1), (-1, -1), NEGRITA, LETRA),
            ('LINEABOVE', (0, -1), (-1, -1), 1.2, TEXTO),
            ('NOSPLIT', (0, -2), (-1, -1)),  # El total no queda solo en otra hoja.
        ]
    return Table([encabezado, *cuerpo], colWidths=anchos, repeatRows=1, style=formato)


def _alto(partes, ancho):
    """Lo que ocupan varias piezas, una debajo de otra."""
    return sum(parte.wrap(ancho, A4[1])[1] + parte.getSpaceAfter() for parte in partes)


def _titulo(texto, tabla, ancho, nota=None):
    """El título de una tabla, con ella debajo.

    Si no entran los títulos de las columnas y dos filas, todo pasa a la hoja
    siguiente: así el título nunca queda solo al final de una.
    """
    partes = [_parrafo(texto, TITULO)] + ([_parrafo(nota, SECUNDARIO)] if nota else [])
    tabla.wrap(ancho, A4[1])  # Calcula el alto de las filas.
    alto = _alto(partes, ancho) + sum(tabla._rowHeights[:3])
    return [Spacer(1, 18), CondPageBreak(alto), *partes, tabla]


def _cuadros(cuadros, ancho, borde):
    """Datos grandes en una fila: cada uno es (valor, textos que van debajo)."""
    celdas = [
        [_parrafo(valor, DESTACADO), *(_parrafo(texto, SECUNDARIO) for texto in textos)]
        for valor, textos in cuadros
    ]
    formato = [
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('LEFTPADDING', (0, 0), (-1, -1), AIRE / 2),
        ('RIGHTPADDING', (0, 0), (-1, -1), AIRE / 2),
    ]
    if borde:
        formato += [
            ('GRID', (0, 0), (-1, -1), 0.8, BORDE),
            ('TOPPADDING', (0, 0), (-1, -1), 8),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
        ]
    return Table([celdas], colWidths=[ancho / len(celdas)] * len(celdas), style=formato)


# Gráfico de tendencia


def _rotulo(x, y, texto, ancla='start', destacado=False):
    """Un texto del gráfico. Si le falta alguna letra a la de la web, va todo en la de reserva."""
    letra = NEGRITA if destacado else NORMAL
    if any(ord(signo) not in pdfmetrics.getFont(letra).face.charToGlyph for signo in texto):
        letra = RESERVA
    return String(
        x, y, texto, textAnchor=ancla, fontName=letra, fontSize=LETRA_GRAFICO,
        fillColor=TEXTO if destacado else SUAVE,
    )


def _punto_real(x, y, escala=1):
    return Circle(x, y, 5 * escala, fillColor=TEXTO, strokeColor=white, strokeWidth=escala)


def _punto_proyectado(x, y, escala=1):
    lado = 7 * escala
    return Polygon(
        [x, y + lado, x + lado, y, x, y - lado, x - lado, y],
        fillColor=AMARILLO, strokeColor=TEXTO, strokeWidth=1.5 * escala,
    )


def _linea_recta(x1, y1, x2, y2):
    return Line(x1, y1, x2, y2, strokeColor=RECTA, strokeWidth=2, strokeLineCap=1)


def _leyenda(y):
    """Qué es cada figura, en una fila."""
    leyenda, x = Group(), 0
    for texto, ancho, figura in (
        ('Ventas reales', 14, lambda x: _punto_real(x + 7, y)),
        ('Recta de tendencia', 22, lambda x: _linea_recta(x + 1, y, x + 21, y)),
        ('Proyección', 16, lambda x: _punto_proyectado(x + 8, y)),
    ):
        leyenda.add(figura(x))
        leyenda.add(_rotulo(x + ancho + 7, y - 4, texto))
        x += ancho + 7 + pdfmetrics.stringWidth(texto, NORMAL, LETRA_GRAFICO) + 20
    return leyenda


def dibujar_tendencia(grafico, unidad_medida, nombre_periodo):
    """El gráfico de la web (_grafico.html), con líneas y figuras, y su leyenda encima.

    grafico es lo que da _datos_grafico: posiciones y textos ya listos. Allí la
    altura se mide desde arriba y en ReportLab desde abajo: arriba() la da vuelta.
    """
    def arriba(y):
        return grafico['alto'] - float(y)

    izquierda, derecha = float(grafico['izquierda']), float(grafico['derecha'])
    futuro, recta, escala = grafico['futuro'], grafico['recta'], float(grafico['escala'])
    dibujo = Drawing(grafico['ancho'], grafico['alto'] + ALTO_LEYENDA)
    dibujo.hAlign = 'CENTER'
    dibujo.add(_leyenda(grafico['alto'] + ALTO_LEYENDA - 10))
    dibujo.add(Rect(
        float(futuro['x']), arriba(futuro['y'] + futuro['alto']),
        float(futuro['ancho']), futuro['alto'], fillColor=AVISO, strokeColor=None,
    ))
    dibujo.add(_rotulo(0, arriba(14), _en_mayuscula(unidad_medida), destacado=True))
    for marca in grafico['marcas']:
        y = arriba(marca['y'])
        dibujo.add(Line(
            izquierda, y, derecha, y, strokeColor=EJE if marca['principal'] else BORDE, strokeWidth=1
        ))
        dibujo.add(_rotulo(izquierda - 8, y - 4, marca['texto'], 'end'))
    base = arriba(grafico['base'])
    for nombre in grafico['nombres']:
        dibujo.add(_rotulo(float(nombre['x']), base - 18, nombre['texto'], 'middle'))
    dibujo.add(_rotulo(
        float(grafico['centro']), base - 42, _en_mayuscula(nombre_periodo), 'middle', destacado=True
    ))
    dibujo.add(_linea_recta(
        float(recta['x1']), arriba(recta['y1']), float(recta['x2']), arriba(recta['y2'])
    ))
    # Un fondo claro separa cada número de la recta y las guías. Va antes que los puntos.
    for punto in grafico['proyectados']:
        if punto['con_valor']:
            x, y = float(punto['x']), arriba(punto['y']) + 13
            ancho = pdfmetrics.stringWidth(punto['valor'], NEGRITA, LETRA_GRAFICO) + 4
            dibujo.add(Rect(x - ancho / 2, y - 2, ancho, 13, fillColor=AVISO, strokeColor=None))
            dibujo.add(_rotulo(x, y, punto['valor'], 'middle', destacado=True))
    for punto in grafico['reales']:
        dibujo.add(_punto_real(float(punto['x']), arriba(punto['y']), escala))
    for punto in grafico['proyectados']:
        dibujo.add(_punto_proyectado(float(punto['x']), arriba(punto['y']), escala))
    return dibujo


# Partes del reporte, en su orden


def _encabezado(datos):
    empresa, periodos = datos['empresa'], [fila['etiqueta'] for fila in datos['filas']]
    rango = periodos[0] if len(periodos) == 1 else f'{periodos[0]} a {periodos[-1]}'
    return [
        _parrafo('Presupuesto de ventas', SECUNDARIO),
        _parrafo(empresa.nombre, EMPRESA),
        _parrafo(f'{rango} · {empresa.unidad_medida} · {empresa.moneda}', SECUNDARIO),
        _parrafo(f"Generado el {datos['fecha']:%d/%m/%Y} por {datos['usuario']}", SECUNDARIO),
        Spacer(1, 10),
    ]


def _avisos(datos, ancho):
    """Un recuadro por aviso; nada si no hay ninguno."""
    partes = []
    for titulo, texto in datos['avisos']:
        partes += [
            Table(
                [[[_parrafo(titulo, TOTAL), _parrafo(texto)]]],
                colWidths=[ancho],
                style=[
                    ('BACKGROUND', (0, 0), (-1, -1), AVISO),
                    ('BOX', (0, 0), (-1, -1), 0.8, AVISO_BORDE),
                    ('TOPPADDING', (0, 0), (-1, -1), 6),
                    ('BOTTOMPADDING', (0, 0), (-1, -1), 7),
                ],
            ),
            Spacer(1, 6),
        ]
    return partes


def _destacados(datos, ancho):
    empresa, confiabilidad = datos['empresa'], datos['confiabilidad']
    netas = datos['total_montos'][2]
    r2 = f" (R² = {confiabilidad['r2']})" if confiabilidad['r2'] else ''
    return _cuadros([
        (f"{datos['total_unidades']} {empresa.unidad_medida}", ['en total']),
        (netas if netas == '—' else f'{netas} {empresa.moneda}', ['ventas netas']),
        (confiabilidad['nombre'] or '—', [f'confiabilidad{r2}']),
    ], ancho, borde=True)


def _tendencia(datos, ancho):
    """El título, la ecuación y el gráfico, siempre juntos en una hoja."""
    grafico = dibujar_tendencia(
        datos['grafico'], datos['empresa'].unidad_medida, datos['nombre_periodo']
    )
    grafico.renderScale = min(1, ancho / grafico.width)  # Se achica si no entra; no se agranda.
    partes = [
        _parrafo('Tendencia de las ventas', TITULO),
        _parrafo(f"Ecuación de la recta: {datos['ecuacion']}"),
        _parrafo('Y son las unidades de la empresa y X es el número del periodo.', SECUNDARIO),
        Spacer(1, 10),
        grafico,
    ]
    return [Spacer(1, 18), CondPageBreak(_alto(partes, ancho)), *partes]


def _por_periodo(datos, ancho):
    minimos = _anchos_periodo(datos)
    sobra = (ancho - sum(minimos)) / len(minimos)
    tabla = _tabla(_titulos_periodo(datos), _filas_periodo(datos), [m + sobra for m in minimos])
    return _titulo(f"Presupuesto por periodo ({datos['empresa'].moneda})", tabla, ancho)


def _por_categoria(datos, ancho):
    """Una sola tabla con el total de todos los periodos (D-H8)."""
    titulo, empresa, detalle = 'Por categoría y producto', datos['empresa'], datos['detalle']
    if not detalle:
        return [Spacer(1, 18), CondPageBreak(60), _parrafo(titulo, TITULO),
                _parrafo(datos['detalle_aviso'] or '—')]
    filas = [[fila['nombre'], fila['unidades'], fila['ventas_brutas']] for fila in detalle]
    filas.append(['Total', datos['total_unidades'], datos['total_montos'][0]])
    numeros = [max(_ancho(columna), 130) for columna in list(zip(*filas))[1:]]
    tabla = _tabla(
        ['Categoría y producto', _en_mayuscula(empresa.unidad_medida), f'Ventas brutas ({empresa.moneda})'],
        filas,
        [ancho - sum(numeros), *numeros],
        estilos=[PRODUCTO if fila['es_producto'] else CUERPO for fila in detalle] + [TOTAL],
    )
    cuantos = len(datos['filas'])
    nota = 'Total del periodo' if cuantos == 1 else f'Total de los {cuantos} periodos'
    return _titulo(titulo, tabla, ancho, nota)


def _indicadores(datos, ancho):
    cuadros = [(i['valor'], [i['nombre'], i['detalle']]) for i in datos['indicadores']]
    return _titulo('Indicadores', _cuadros(cuadros, ancho, borde=False), ancho)


def _controles(datos, ancho):
    resultados = {True: 'Cuadra', False: 'No cuadra', None: '—'}
    filas = [[c['regla'], resultados[c['cumple']]] for c in datos['controles']]
    tabla = _tabla(
        ['Qué se comprueba en cada periodo', 'Resultado'], filas, [ancho - 110, 110], total=False
    )
    return _titulo('Controles de cuadre', tabla, ancho)


def partes_reporte(datos):
    """Los títulos, textos y tablas del reporte, en el orden del PLAN."""
    ancho = _hoja(datos)[0] - 2 * MARGEN
    return [
        *_encabezado(datos),
        *_avisos(datos, ancho),
        _destacados(datos, ancho),
        *_tendencia(datos, ancho),
        *_por_periodo(datos, ancho),
        *_por_categoria(datos, ancho),
        *_indicadores(datos, ancho),
        *_controles(datos, ancho),
    ]


def generar_reporte(datos):
    """El reporte en PDF, en bytes."""
    hoja = _hoja(datos)
    ancho = hoja[0] - 2 * MARGEN
    empresa = datos['empresa'].nombre

    def pie(lienzo, documento):
        nombre = _parrafo(f'Predicont · {empresa}', SECUNDARIO)
        alto = nombre.wrap(ancho - 60, PIE)[1]
        nombre.drawOn(lienzo, MARGEN, MARGEN - 2 + 12 - alto)
        lienzo.setFont(NORMAL, LETRA)
        lienzo.setFillColor(SUAVE)
        lienzo.drawRightString(hoja[0] - MARGEN, MARGEN, f'Hoja {documento.page}')

    archivo = BytesIO()
    documento = BaseDocTemplate(
        archivo, pagesize=hoja, title=f'Presupuesto de ventas de {empresa}', author='Predicont'
    )
    marco = Frame(
        MARGEN, MARGEN + PIE - 20, ancho, hoja[1] - 2 * MARGEN - PIE + 20,
        leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0,
    )
    documento.addPageTemplates(PageTemplate(frames=[marco], onPage=pie))
    documento.build(partes_reporte(datos))
    return archivo.getvalue()
